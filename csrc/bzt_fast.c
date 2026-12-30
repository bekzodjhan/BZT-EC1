#include "bzt_fast.h"

#include <math.h>
#include <string.h>

/* The hybrid format is A21's geometry with both ring grids available; the encoder picks the
 * more accurate one, so the error is min(2^-23, d * 2^-17) inside [1,128). */
const afmt BZT_A21H = {"a21h", 8, 21, 7, 22, 0, 5, 127, 255};

static inline uint64_t round_shift(uint64_t v, int s)
{
    if (s <= 0) return v << (-s);
    if (s > 63) return 0;
    uint64_t q = v >> s;
    uint64_t rem = v & ((1ull << s) - 1);
    uint64_t half = 1ull << (s - 1);
    if (rem > half || (rem == half && (q & 1))) q++;
    return q;
}

static inline double ring_u_fast(const afmt *f, uint32_t r)
{
    if (f->grid == 0) return (double)r * bf_pow2i(-f->F);
    if (r == 0) return 0.0;
    int K = f->F - 1, m2 = K - f->hull_s;
    unsigned side = r >> K;
    uint32_t j = r & ((1u << K) - 1);
    if (side) j = (1u << K) - 1 - j;
    int g = ((1 << f->hull_s) - 1) - (int)(j >> m2);
    uint32_t m = j & ((1u << m2) - 1);
    double d = (double)((1u << m2) + m) * bf_pow2i(-(g + 2 + m2));
    return side ? 1.0 - d : d;
}

double bf_decode(const afmt *f, uint32_t code)
{
    uint32_t sign = code & BF_SIGN;
    unsigned cls = (code >> BF_CLASS_SHIFT) & 3u;
    uint32_t payload = code & ((1u << BF_CLASS_SHIFT) - 1);
    double v;
    if (cls == BZT_BODY) {
        unsigned ef = payload >> f->M;
        uint32_t frac = payload & ((1u << f->M) - 1);
        if (ef == (unsigned)f->emax) return sign ? -INFINITY : INFINITY;
        if (ef == 0) v = (double)frac * bf_pow2i(1 - f->bias - f->M);
        else v = (double)((1u << f->M) + frac) * bf_pow2i((int)ef - f->bias - f->M);
    } else if (cls == BZT_RING) {
        uint32_t n = payload >> f->F;
        uint32_t r = payload & ((1u << f->F) - 1);
        v = (double)n + ring_u_fast(f, r);
    } else if (cls == BZT_INF) {
        return sign ? -INFINITY : INFINITY;
    } else {
        return NAN;
    }
    return sign ? -v : v;
}

double bf_decode_hybrid(const afmt *f, uint32_t code)
{
    unsigned cls = (code >> BF_CLASS_SHIFT) & 3u;
    if (cls == BZT_INF) {                      /* class 10: payload 0 = inf, else uniform ring */
        if ((code & ((1u << BF_CLASS_SHIFT) - 1)) == 0) return (code & BF_SIGN) ? -INFINITY : INFINITY;
        afmt fix = *f;
        fix.grid = 0;
        fix.name = "a21h_fix";
        uint32_t c2 = (BZT_RING << BF_CLASS_SHIFT) | (code & ((1u << BF_CLASS_SHIFT) - 1));
        double v = bf_decode(&fix, c2);
        return (code & BF_SIGN) ? -v : v;
    }
    if (cls == BZT_NAN) return NAN;
    afmt hull = *f;
    hull.grid = 1;
    return bf_decode(&hull, code);
}

/* ---------------------------------------------------------------- encode */

/* Also returns the exact absolute rounding error in `*err` (0 when the value is exact in
 * BODY), so the ring/body decision never needs to decode both candidates. */
static inline uint32_t encode_body(const afmt *f, double a, uint32_t sgn, int *ok, double *err)
{
    uint64_t bits;
    memcpy(&bits, &a, 8);
    int e = (int)((bits >> 52) & 0x7FF) - 1023;
    uint64_t sig = (bits & ((1ull << 52) - 1)) | (1ull << 52);   /* a = sig * 2^(e-52) */
    int k = e;
    *err = 0.0;
    if (k < 1 - f->bias) {                                       /* subnormal in-format */
        int shift = 53 - e - f->bias - f->M;
        uint64_t m = round_shift(sig, shift);
        *ok = 1;
        if (m == 0) return sgn;
        if (m >= (1ull << f->M)) return sgn | (BZT_BODY << BF_CLASS_SHIFT) | (1u << f->M);
        return sgn | (BZT_BODY << BF_CLASS_SHIFT) | (uint32_t)m;
    }
    int shift = 52 - f->M;
    uint64_t m = round_shift(sig, shift);
    if (m >= (1ull << (f->M + 1))) { m >>= 1; k++; }
    int ef = k + f->bias;
    if (ef > f->emax - 1) { *ok = 0; return sgn | BF_CANON_INF; }
    *ok = 1;
    double resid = (double)sig - (double)(m << shift);            /* exact */
    if (resid < 0) resid = -resid;
    *err = resid * bf_pow2i(k - 52);
    return sgn | (BZT_BODY << BF_CLASS_SHIFT) | ((uint32_t)ef << f->M) |
           (uint32_t)(m - (1ull << f->M));
}

/* Ring geometry, one implementation for both grids.

 * The hybrid encoder needs a candidate from each grid, and both start from the same integer
 * split, so the split and the level chain live here once and are shared. `ring_split` is taken
 * by value by both builders because the uniform grid bumps `n` when the fraction rounds up
 * past 1 — the hull candidate must not see that bump.
 */
typedef struct { uint32_t n; double fp; } ring_split;

static inline ring_split ring_split_of(double a)
{
    double fl = floor(a);
    ring_split s;
    s.n = (uint32_t)fl;
    s.fp = a - fl;                                        /* exact */
    return s;
}

/* Uniform grid: the nearest multiple of 2^-F, wrapping into the next integer when the fraction
 * rounds up past 1. The error after that wrap is `1 - fp`, not zero (F-S8: reporting zero let
 * the uniform code beat a hull code that was 2000x more accurate). */
static inline uint32_t ring_uniform(const afmt *f, ring_split s, double *err, int *maybe)
{
    uint32_t r = (uint32_t)(long long)rint(s.fp * (double)(1u << f->F));
    *err = 0.0;
    if (maybe) *maybe = 0;
    if (r == (1u << f->F)) {
        r = 0;
        s.n++;
        *err = 1.0 - s.fp;
    } else {
        *err = fabs(s.fp - (double)r * bf_pow2i(-f->F));
        if (maybe && 2.0 * *err > bf_pow2i(-f->F)) *maybe = 1;
    }
    return (BZT_RING << BF_CLASS_SHIFT) | (s.n << f->F) | r;
}

/* Hull grid: the level `g` holding the distance `d` to the nearer integer, then the nearest
 * multiple of that level's step. */
static inline uint32_t ring_hull(const afmt *f, ring_split s, double *err, int *maybe)
{
    int K = f->F - 1, m2 = K - f->hull_s, S = 1 << f->hull_s;
    unsigned side = s.fp > 0.5;
    double d = side ? 1.0 - s.fp : s.fp;
    *err = 0.0;
    *maybe = 0;
    if (d <= 0.0) return (BZT_RING << BF_CLASS_SHIFT) | (s.n << f->F);   /* exactly an integer */
    int g;
    if (d >= 0.5) g = 0;
    else {
        uint64_t db;
        memcpy(&db, &d, 8);
        g = -((int)((db >> 52) & 0x7FF) - 1023) - 2;
        if (g < 0) g = 0;
        if (g > S - 1) g = S - 1;
    }
    int m = 0;
    if (!(g == S - 1 && d < bf_pow2i(-(S + 1)))) {
        double t = d * bf_pow2i(g + 2) - 1.0;              /* exact, in [0,1) */
        m = (int)(long long)rint(t * (double)(1u << m2));
        if (m >= (1 << m2)) { m = 0; g -= 1; if (g < 0) { g = 0; m = (1 << m2) - 1; } }
        double resid = t * (double)(1u << m2) - (double)m;
        if (resid < 0) resid = -resid;
        *err = resid * bf_pow2i(-(g + 2 + m2));
        /* refine when the rounding was not clean or when the code sits on a binade edge,
         * where the neighbouring binade (a different step) can hold a nearer point; also when
         * the residual is exactly half a step, because then two codes tie and the canonical one
         * is decided by payload parity, which only the refinement loop applies (F-S9) */
        if (m == 0 || m == (1 << m2) - 1 || resid == 0.5) *maybe = 1;
    } else {
        /* clamped to the deepest gap: the code r = 0 means u = 0, so the error is d */
        *err = d;
        *maybe = 1;                       /* a neighbour code may reach the real gap */
    }
    uint32_t j = ((uint32_t)(S - 1 - g) << m2) | (uint32_t)m;
    if (side) j = (1u << K) - 1 - j;
    return (BZT_RING << BF_CLASS_SHIFT) | (s.n << f->F) | ((side << K) | j);
}

/* Direct ring candidate of one grid, plus its absolute error. */
static inline uint32_t encode_ring(const afmt *f, double a, uint32_t sgn, double *err,
                                  int *maybe)
{
    (void)sgn;
    ring_split s = ring_split_of(a);
    return f->grid ? ring_hull(f, s, err, maybe) : ring_uniform(f, s, err, maybe);
}

/* Canonical-order tie-break: class rank, then even payload, then the smaller code. The fast
 * path used to compare only the error, so an exact tie between two equally distant ring codes
 * kept whichever the loop saw first — the -1/+1 neighbour, i.e. an odd payload — while the
 * format rule (and the Python encoder) wants the even code (F-S9, found by the wrap-band parity
 * test: `1.9999999403949005` encoded as 0x76FFFF here and 0x76FFFE in Python, same value). */
static inline int ring_tie_less(uint32_t c1, uint32_t c2)
{
    unsigned k1 = (c1 >> BF_CLASS_SHIFT) & 3u, k2 = (c2 >> BF_CLASS_SHIFT) & 3u;
    if (k1 != k2) return k1 < k2;
    unsigned p1 = c1 & 1u, p2 = c2 & 1u;
    if (p1 != p2) return p1 < p2;
    return c1 < c2;
}

/* Refine a ring candidate over its neighbourhood, comparing *exact* residuals.

 * Doubles are enough to find the seed, but not to settle a tie: two codes can sit at exactly the
 * same distance, and then the format wants the even payload. `a52` is the value scaled by 2^52
 * (exact, see `ring_exact_resid`), so the comparison is integer and the result matches the
 * Python encoder bit for bit — that is what `tests/test_native_parity.py` pins down for the
 * near-integer band (F-S9).
 */
static inline uint64_t ring_u52(const afmt *f, uint32_t r)
{
    if (f->grid == 0) return (uint64_t)r << (52 - f->F);
    if (r == 0) return 0;
    int K = f->F - 1, m2 = K - f->hull_s;
    unsigned side = r >> K;
    uint32_t j = r & ((1u << K) - 1);
    if (side) j = (1u << K) - 1 - j;
    int g = ((1 << f->hull_s) - 1) - (int)(j >> m2);
    uint32_t m = j & ((1u << m2) - 1);
    uint64_t mant = (1u << m2) + m;                 /* u = mant * 2^-(g+2+m2) */
    int scale = 52 - (g + 2 + m2);
    return side ? (1ull << 52) - (mant << scale) : (mant << scale);
}

/* |a - (nn + u(r))| * 2^52, exactly. a52 < 2^60 for a < 2^7, so the difference fits int64. */
static inline uint64_t ring_exact_resid(int64_t a52, uint32_t nn, uint64_t u52)
{
    int64_t d = a52 - (int64_t)nn * 4503599627370496LL - (int64_t)u52;
    return d < 0 ? (uint64_t)(-d) : (uint64_t)d;
}

static uint32_t ring_refine(const afmt *f, double a, uint32_t r0code, double *err)
{
    int64_t a52 = (int64_t)floor(a) * 4503599627370496LL
                + (int64_t)llround((a - floor(a)) * 4503599627370496.0);
    uint32_t nn0 = (r0code & ((1u << BF_CLASS_SHIFT) - 1)) >> f->F;
    int64_t r0 = (int64_t)(r0code & ((1u << f->F) - 1));
    uint32_t zone = (1u << f->N), top = 1u << f->F;
    uint32_t best = r0code;
    uint64_t best_resid = 0;
    int have = 0;
    /* +-1 is the proven width: `benchmarks/ring_window.py` scans every Voronoi cell and finds the
     * nearest code at most one step from the seed, and `bzt.c` (the reference) searches the same
     * six codes. A wider window was never needed and cost four extra candidate evaluations. */
    for (int dr = -1; dr <= 1; dr++) {
        for (int dn = 0; dn <= 1; dn++) {
            int64_t nn = (int64_t)nn0 + dn, rr = r0 + dr;
            while (rr < 0) { rr += top; nn -= 1; }
            while (rr >= (int64_t)top) { rr -= top; nn += 1; }
            if (nn < 1 || nn >= (int64_t)zone) continue;
            uint32_t code = (BZT_RING << BF_CLASS_SHIFT) | ((uint32_t)nn << f->F) | (uint32_t)rr;
            uint64_t resid = ring_exact_resid(a52, (uint32_t)nn, ring_u52(f, (uint32_t)rr));
            if (!have || resid < best_resid || (resid == best_resid && ring_tie_less(code, best))) {
                best_resid = resid;
                best = code;
                have = 1;
            }
        }
    }
    if (have) *err = (double)best_resid * bf_pow2i(-52);
    return best;
}

uint32_t bf_encode(const afmt *f, double x)
{
    uint64_t bits;
    memcpy(&bits, &x, 8);
    uint32_t sgn = (uint32_t)(bits >> 63) << 31;
    uint64_t mag = bits & 0x7FFFFFFFFFFFFFFFULL;
    if (mag == 0) return sgn;
    if (mag > 0x7FF0000000000000ULL) return sgn | BF_CANON_NAN;
    if (mag == 0x7FF0000000000000ULL) return sgn | BF_CANON_INF;
    double a = x < 0 ? -x : x;
    int ok;
    double re;
    int maybe;
    if (a >= 1.0 && a < (double)(1u << f->N)) {
        uint32_t ring = encode_ring(f, a, 0, &re, &maybe);
        if (f->grid && maybe) ring = ring_refine(f, a, ring, &re);
        if (f->grid == 0) return sgn | ring;      /* uniform grid: never worse than BODY here */
        /* hull: only a coarse ring code can lose to BODY, so encode BODY lazily */
        double body_floor = bf_pow2i(-(f->M + 1));
        if (re <= body_floor) return sgn | ring;
        double be;
        uint32_t body = encode_body(f, a, 0, &ok, &be);
        if (!ok) return sgn | ring;
        return sgn | (re <= be ? ring : body);
    }
    double be;
    uint32_t body = encode_body(f, a, 0, &ok, &be);
    return sgn | (ok ? body : BF_CANON_INF);
}

/* Shared hybrid encoder. `canon_inf` is the format's canonical infinity and `zero` the
 * canonical zero code: v1.3 keeps +-INF in class 2 and +-0 in class 0, v1.4 moves both into
 * BODY, which is the only difference between the two versions. */
static uint32_t encode_hybrid_core(const afmt *f, double x, uint32_t canon_inf, uint32_t zero)
{
    uint64_t bits;
    memcpy(&bits, &x, 8);
    uint32_t sgn = (uint32_t)(bits >> 63) << 31;
    uint64_t mag = bits & 0x7FFFFFFFFFFFFFFFULL;
    if (mag == 0) return sgn | zero;
    if (mag > 0x7FF0000000000000ULL) return sgn | BF_V14_CANON_NAN;
    if (mag == 0x7FF0000000000000ULL) return sgn | canon_inf;
    double a = x < 0 ? -x : x;
    int ok;
    double be, he, fe;
    uint32_t body = encode_body(f, a, 0, &ok, &be);
    if (body == 0u) body = zero;          /* underflow: the format's canonical +-0 (F-13) */
    if (a < 1.0 || a >= (double)(1u << f->N)) return sgn | (ok ? body : canon_inf);
    afmt hull = *f;
    hull.grid = 1;
    ring_split split = ring_split_of(a);
    int maybe_h;
    uint32_t rh = ring_hull(&hull, split, &he, &maybe_h);
    uint32_t rf0 = ring_uniform(&hull, split, &fe, NULL);
    uint32_t rf = (rf0 & ((1u << BF_CLASS_SHIFT) - 1)) | (2u << BF_CLASS_SHIFT);
    if (maybe_h) {                               /* hull only refines when it is uncertain */
        /* seed the refinement with the hull candidate's own error: seeding it with the
         * uniform error let a worse neighbour replace an exact hull code (F-16) */
        double e2 = he;
        uint32_t r2 = ring_refine(&hull, a, rh, &e2);
        /* a tie counts as an improvement: the refined code is the even-payload one (F-S9) */
        if (e2 < he || (e2 == he && ring_tie_less(r2, rh))) { rh = r2; he = e2; }
    }
    /* tie-break is the format rule: class rank, then even code, then smaller code */
    uint32_t pick;
    double pe;
    if (he < fe || (he == fe && (rh >> BF_CLASS_SHIFT) < (rf >> BF_CLASS_SHIFT))) {
        pick = rh;
        pe = he;
    } else {
        pick = rf;
        pe = fe;
    }
    if (ok) {
        if (be < pe) { pick = body; pe = be; }
        else if (be == pe) {
            unsigned kp = (pick >> BF_CLASS_SHIFT) & 3u;
            if (kp > 1u || ((kp == 1u) && ((pick & 1u) != 0))) pick = body;
        }
    }
    return sgn | pick;
}

uint32_t bf_encode_hybrid(const afmt *f, double x)
{
    return encode_hybrid_core(f, x, BF_CANON_INF, 0u);
}

uint32_t bf_encode_v14(const afmt *f, double x)
{
    /* Infinity is BODY with the top exponent, so the code depends on the layout. Using the
     * E=8/M=21 constant here made a21h14_n9 encode infinity (and every overflow) as 2^512. */
    uint32_t inf = (uint32_t)(BZT_BODY << BF_CLASS_SHIFT)
                 | (((1u << (unsigned)f->E) - 1u) << (unsigned)f->M);
    return encode_hybrid_core(f, x, inf, BZT_BODY << BF_CLASS_SHIFT);
}

double bf_decode_v14(const afmt *f, uint32_t code)
{
    unsigned cls = (code >> BF_CLASS_SHIFT) & 3u;
    uint32_t sign = code & BF_SIGN;
    if (cls == BZT_NAN) return NAN;
    if (cls == BZT_BODY) return bf_decode(f, code);        /* E = 0xFF -> +-INF */
    afmt g = *f;
    g.grid = (cls == BZT_RING) ? 1 : 0;                    /* 00 hull, 10 uniform, no hole */
    uint32_t c2 = (BZT_RING << BF_CLASS_SHIFT) | (code & ((1u << BF_CLASS_SHIFT) - 1));
    double v = bf_decode(&g, c2);
    return sign ? -v : v;
}

/* ---------------------------------------------------------------- v1.4 exact order */
/* Every finite value is sign * p * 2^-k with p < 2^128 and k <= 147, so the exact magnitude
 * p * 2^(148-k) is an integer below 2^275 and fits in five 64-bit limbs. */

#define V14_K_SCALE 148
#define V14_LIMBS 5

typedef struct { int bucket; uint64_t mag[V14_LIMBS]; } v14_key;

static void v14_mag_shift(unsigned __int128 p, int shift, uint64_t out[V14_LIMBS])
{
    /* p < 2^128, so p << off needs three limbs and must be built from 64-bit pieces:
     * shifting the 128-bit value itself would silently drop the top bits. */
    for (int i = 0; i < V14_LIMBS; i++) out[i] = 0;
    int limb = shift / 64, off = shift % 64;
    uint64_t lo = (uint64_t)p, hi = (uint64_t)(p >> 64), w[3];
    if (off == 0) {
        w[0] = lo; w[1] = hi; w[2] = 0;
    } else {
        w[0] = lo << off;
        w[1] = (hi << off) | (lo >> (64 - off));
        w[2] = hi >> (64 - off);
    }
    for (int i = 0; i < 3 && limb + i < V14_LIMBS; i++) out[limb + i] = w[i];
}

/* 0 on success, 1 for NaN, 2 for infinity (bucket only). */
static int v14_key_of(const afmt *f, uint32_t code, v14_key *k)
{
    unsigned cls = (code >> BF_CLASS_SHIFT) & 3u;
    uint32_t payload = code & ((1u << BF_CLASS_SHIFT) - 1);
    int neg = (code & BF_SIGN) != 0;
    for (int i = 0; i < V14_LIMBS; i++) k->mag[i] = 0;
    if (cls == BZT_NAN) { k->bucket = 6; return 1; }
    if (cls == BZT_BODY) {
        unsigned ef = payload >> f->M;
        uint32_t m = payload & ((1u << f->M) - 1);
        if (ef == (unsigned)f->emax) { k->bucket = neg ? 0 : 5; return 2; }
        if (ef == 0) {
            if (m == 0) { k->bucket = neg ? 2 : 3; return 0; }
            v14_mag_shift((unsigned __int128)m, V14_K_SCALE - (f->bias + f->M - 1), k->mag);
            k->bucket = neg ? 1 : 4;
            return 0;
        }
        {
            unsigned __int128 p = ((unsigned __int128)1 << f->M) | m;
            int kk = f->bias + f->M - (int)ef;
            if (kk < 0) { p <<= -kk; kk = 0; }
            v14_mag_shift(p, V14_K_SCALE - kk, k->mag);
        }
        k->bucket = neg ? 1 : 4;
        return 0;
    }
    {
        afmt g = *f;
        g.grid = (cls == BZT_RING) ? 1 : 0;
        uint32_t n = payload >> f->F, r = payload & ((1u << f->F) - 1);
        double u = ring_u_fast(&g, r);
        /* u is dyadic: recover p and k exactly from its binary expansion */
        uint64_t ub;
        memcpy(&ub, &u, 8);
        int ex = (int)((ub >> 52) & 0x7FF);
        uint64_t frac = ub & ((1ull << 52) - 1);
        int kk;
        unsigned __int128 p;
        if (ex == 0) { kk = 1074; p = frac; }             /* subnormal double: u < 2^-1022 */
        else {
            int e = ex - 1023;
            p = frac | (1ull << 52);
            kk = 52 - e;
            while (kk > 0 && (p & 1) == 0) { p >>= 1; kk--; }
            if (kk < 0) { p <<= -kk; kk = 0; }
        }
        if (p == 0) { k->bucket = neg ? 2 : 3; return 0; }
        {
            unsigned __int128 val = ((unsigned __int128)n << kk) + p;   /* n + u = val / 2^kk */
            v14_mag_shift(val, V14_K_SCALE - kk, k->mag);
        }
    }
    k->bucket = neg ? 1 : 4;
    return 0;
}

static int v14_cmp_mag(const uint64_t a[V14_LIMBS], const uint64_t b[V14_LIMBS])
{
    for (int i = V14_LIMBS - 1; i >= 0; i--)
        if (a[i] != b[i]) return a[i] < b[i] ? -1 : 1;
    return 0;
}

int bf_cmp_v14(const afmt *f, uint32_t a, uint32_t b)
{
    v14_key ka, kb;
    v14_key_of(f, a, &ka);
    v14_key_of(f, b, &kb);
    if (ka.bucket != kb.bucket) return ka.bucket < kb.bucket ? -1 : 1;
    if (ka.bucket == 6 || ka.bucket == 0 || ka.bucket == 5) return 0;   /* NaN / +-INF */
    {
        int c = v14_cmp_mag(ka.mag, kb.mag);
        return ka.bucket == 1 ? -c : c;          /* negatives: larger magnitude sorts first */
    }
}

/* ---------------------------------------------------------------- posit32 es=2 */
/* Mirrors bzt_ce32/posit.py::encode_frac / decode_frac (Posit Standard 2022, es = 2). */

#define P32_NAR 0x80000000u
#define P32_MAXPOS 0x7FFFFFFFu
#define P32_ES 2

static inline int p32_flog2(double u)
{
    uint64_t b;
    memcpy(&b, &u, 8);
    return (int)((b >> 52) & 0x7FF) - 1023;
}

uint32_t posit32_encode(double x)
{
    if (x != x) return P32_NAR;
    uint32_t sgn = signbit(x) ? 0x80000000u : 0;
    double u = fabs(x);
    if (u == 0.0) return sgn;
    if (isinf(u)) return sgn | P32_MAXPOS;
    int k = p32_flog2(u);
    for (int guard = 0; guard < 8; guard++) {
        int q = k >> P32_ES;                       /* floor(k / 4) */
        int reglen = q >= 0 ? q + 2 : -q + 1;
        int fb = 31 - reglen - P32_ES;
        if (fb < 0) return sgn | P32_MAXPOS;
        int e = k - q * (1 << P32_ES);             /* 0..3 */
        double v = u * bf_pow2i(-k);               /* in [1,2), exact */
        if (fb > 30) return sgn | P32_MAXPOS;
        double fscale = (double)(1u << fb);
        double fv = rint((v - 1.0) * fscale);
        if (fv >= fscale) {
            fv = 0.0;
            if (++e >= (1 << P32_ES)) {
                e = 0;
                k++;
                continue;
            }
        }
        uint32_t bits = 0;
        int len = 0;
        if (q >= 0) {
            for (int i = 0; i <= q; i++) { bits = (bits << 1) | 1u; len++; }
            bits = (bits << 1); len++;              /* terminator 0 */
        } else {
            for (int i = 0; i < -q; i++) { bits = (bits << 1); len++; }
            bits = (bits << 1) | 1u; len++;         /* terminator 1 */
        }
        bits = (bits << P32_ES) | (uint32_t)e; len += P32_ES;
        bits = (bits << fb) | ((uint32_t)fv & ((1u << fb) - 1)); len += fb;
        if (len > 31) return sgn | P32_MAXPOS;
        return sgn | (bits << (31 - len));
    }
    return sgn | P32_MAXPOS;
}

double posit32_decode(uint32_t code)
{
    if (code == P32_NAR) return NAN;
    if ((code & 0x7FFFFFFFu) == 0) return 0.0;
    uint32_t sgn = code >> 31;
    uint32_t body = code & 0x7FFFFFFFu;
    /* the two ends of the range: the regime run reaches the end of the word, so there is no
     * terminator bit for the clz count and no fraction bits (fb = 0) */
    if (body == 0x7FFFFFFFu || body == 1u) {
        double val = body == 1u ? bf_pow2i(-120) : bf_pow2i(120);
        return sgn ? -val : val;
    }
    int m;                                    /* leading run length after the first bit */
    if (body & 0x40000000u) m = __builtin_clz(~(body << 1));
    else m = __builtin_clz(body << 1);
    int q = (body & 0x40000000u) ? (m - 1) : -m;
    int reglen = m + 1;
    int fb = 31 - reglen - P32_ES;
    if (fb < 0) return sgn ? -INFINITY : INFINITY;
    int e = (int)((body >> fb) & ((1u << P32_ES) - 1));
    uint32_t fbits = body & ((1u << fb) - 1);
    double f = (double)fbits * bf_pow2i(-fb);
    double val = bf_pow2i(q * (1 << P32_ES) + e) * (1.0 + f);
    return sgn ? -val : val;
}

/* ---------------------------------------------------------------- acc23 */

void acc23_init(acc23 *a) { a->v = 0; a->overflow = 0; }

void acc23_add(acc23 *a, double x)
{
    double scaled = rint(x * 8388608.0);               /* 2^23 */
    if (scaled > 9.0e18 || scaled < -9.0e18) { a->overflow = 1; return; }
    __int128 s = (__int128)a->v + (__int128)(int64_t)scaled;
    if (s > (__int128)INT64_MAX || s < (__int128)INT64_MIN) { a->overflow = 1; return; }
    a->v = (int64_t)s;
}

/* exact for |x| >= 0.5 with the uniform ring grid: the decoded value is k * 2^-23 */
void acc23_add_code(acc23 *a, uint32_t code)
{
    unsigned cls = (code >> BF_CLASS_SHIFT) & 3u;
    uint32_t payload = code & ((1u << BF_CLASS_SHIFT) - 1);
    int64_t units = 0;
    if (cls == BZT_RING) {
        int64_t n = payload >> 22;
        int64_t r = payload & ((1u << 22) - 1);
        units = (n << 23) | (r << 1);
    } else if (cls == BZT_BODY) {
        double v = bf_decode(&BZT_A21, code);
        units = (int64_t)rint(fabs(v) * 8388608.0);
    } else {
        a->overflow = 1;
        return;
    }
    if (code & BF_SIGN) units = -units;
    __int128 s = (__int128)a->v + units;
    if (s > (__int128)INT64_MAX || s < (__int128)INT64_MIN) { a->overflow = 1; return; }
    a->v = (int64_t)s;
}

void acc23_add_code_hybrid(acc23 *a, uint32_t code)
{
    unsigned cls = (code >> BF_CLASS_SHIFT) & 3u;
    if (cls == 2u) {                                     /* uniform ring in the hybrid layout */
        uint32_t payload = code & ((1u << BF_CLASS_SHIFT) - 1);
        int64_t n = payload >> 22, r = payload & ((1u << 22) - 1);
        int64_t units = (n << 23) | (r << 1);
        if (code & BF_SIGN) units = -units;
        __int128 s = (__int128)a->v + units;
        if (s > (__int128)INT64_MAX || s < (__int128)INT64_MIN) { a->overflow = 1; return; }
        a->v = (int64_t)s;
        return;
    }
    acc23_add_code(a, code);                             /* hull/BODY: fall back to a rounding add */
}

/* ---------------------------------------------------------------- acc46 (exact dot) */

void acc46_init(acc46 *a) { a->v = 0; a->overflow = 0; }

double acc46_result(const acc46 *a)
{
    if (a->overflow) return NAN;
    return (double)a->v * (1.0 / 70368744177664.0);      /* 2^-46 */
}

/* value(code) = units * 2^-23 with units = n*2^23 + r*2 (fix grid); a product of two stored
 * values is therefore an integer multiple of 2^-46. */
static inline int64_t fix_units(uint32_t code)
{
    unsigned cls = (code >> BF_CLASS_SHIFT) & 3u;
    uint32_t payload = code & ((1u << BF_CLASS_SHIFT) - 1);
    int64_t units;
    if (cls == BZT_RING) {
        units = ((int64_t)(payload >> 22) << 23) | ((int64_t)(payload & ((1u << 22) - 1)) << 1);
    } else if (cls == BZT_BODY) {
        double v = bf_decode(&BZT_A21, code);
        units = (int64_t)llround(fabs(v) * 8388608.0);
    } else {
        return 0;
    }
    return (code & BF_SIGN) ? -units : units;
}

void acc46_add_product(acc46 *a, uint32_t ca, uint32_t cb)
{
    int64_t ua = fix_units(ca), ub = fix_units(cb);
    a->v += (__int128)ua * (__int128)ub;                 /* units of 2^-46, exact */
}
