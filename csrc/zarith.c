#include "zarith.h"

#define Z_NAN_CODE 0x60000000u
#define Z_SIGN 0x80000000u
#define SMALL_M 21
#define SMALL_BIAS 127
#define LARGE_M 22
#define PAYLOAD 29

typedef unsigned __int128 u128;

/* ---------------------------------------------------------------- magnitude helpers */

static void mag_zero(uint64_t w[ZACC_LIMBS]) {
    for (int i = 0; i < ZACC_LIMBS; i++) w[i] = 0;
}

static int mag_is_zero(const uint64_t w[ZACC_LIMBS]) {
    uint64_t acc = 0;
    for (int i = 0; i < ZACC_LIMBS; i++) acc |= w[i];
    return acc == 0;
}

static int mag_bitlen(const uint64_t w[ZACC_LIMBS]) {
    for (int i = ZACC_LIMBS - 1; i >= 0; i--) {
        if (w[i]) return i * 64 + 64 - __builtin_clzll(w[i]);
    }
    return 0;
}

static int mag_cmp(const uint64_t a[ZACC_LIMBS], const uint64_t b[ZACC_LIMBS]) {
    for (int i = ZACC_LIMBS - 1; i >= 0; i--) {
        if (a[i] != b[i]) return a[i] > b[i] ? 1 : -1;
    }
    return 0;
}

static uint64_t mag_add(uint64_t a[ZACC_LIMBS], const uint64_t b[ZACC_LIMBS]) {
    uint64_t carry = 0;
    for (int i = 0; i < ZACC_LIMBS; i++) {
        u128 s = (u128)a[i] + b[i] + carry;
        a[i] = (uint64_t)s;
        carry = (uint64_t)(s >> 64);
    }
    return carry;
}

/* a -= b, requires a >= b */
static void mag_sub(uint64_t a[ZACC_LIMBS], const uint64_t b[ZACC_LIMBS]) {
    uint64_t borrow = 0;
    for (int i = 0; i < ZACC_LIMBS; i++) {
        u128 d = (u128)a[i] - b[i] - borrow;
        a[i] = (uint64_t)d;
        borrow = (uint64_t)((d >> 64) & 1u);
    }
}

/* a = v << shift for a single 64-bit v */
static void mag_from_u64(uint64_t a[ZACC_LIMBS], uint64_t v, int shift) {
    mag_zero(a);
    if (!v) return;
    int words = shift >> 6, bits = shift & 63;
    if (words >= ZACC_LIMBS) return;
    a[words] |= v << bits;
    if (bits && words + 1 < ZACC_LIMBS) a[words + 1] |= v >> (64 - bits);
}

/* a += v << shift, returning 1 if the value did not fit */
static int mag_add_u64_shifted(uint64_t a[ZACC_LIMBS], uint64_t v, int shift) {
    int words = shift >> 6, bits = shift & 63;
    if (!v) return 0;
    if (words >= ZACC_LIMBS) return 1;
    u128 add = (u128)v << bits;
    uint64_t lo = (uint64_t)add, hi = (uint64_t)(add >> 64);
    uint64_t carry = 0;
    for (int i = words; i < ZACC_LIMBS; i++) {
        uint64_t part = (i == words) ? lo : ((i == words + 1) ? hi : 0);
        u128 s = (u128)a[i] + part + carry;
        a[i] = (uint64_t)s;
        carry = (uint64_t)(s >> 64);
        if (i > words + 1 && !carry) return 0;
    }
    return carry != 0;
}

/* ---------------------------------------------------------------- dyadic rounding */

/* Collapse a magnitude to 64 bits: the value becomes m64 * 2^(*scale + shift), with the discarded
 * low bits folded into *sticky. */
static uint64_t mag_collapse(const uint64_t w[ZACC_LIMBS], int *scale, int *sticky) {
    int bl = mag_bitlen(w);
    if (bl <= 64) return bl ? w[0] : 0;
    int shift = bl - 64;
    int wi = shift >> 6, bi = shift & 63;
    uint64_t m = bi ? ((w[wi] >> bi) | (wi + 1 < ZACC_LIMBS ? w[wi + 1] << (64 - bi) : 0)) : w[wi];
    for (int i = 0; i < wi && !*sticky; i++) {
        if (w[i]) *sticky = 1;
    }
    if (bi && !*sticky && (w[wi] & (((uint64_t)1 << bi) - 1))) *sticky = 1;
    *scale += shift;
    return m;
}

/* q = round_to_nearest_even(m * 2^scale / 2^grid), with `sticky` marking a discarded remainder. */
static uint64_t round_to_grid(uint64_t m, int scale, int sticky, int grid) {
    int sh = grid - scale;
    if (sh <= 0) {
        int left = -sh;
        if (left >= 64) return 0;               /* cannot happen for a correctly derived grid */
        return m << left;
    }
    if (sh > 64) return 0;                      /* |v| < half a grid step */
    if (sh == 64) {
        const uint64_t half = (uint64_t)1 << 63;
        if (m > half) return 1;
        if (m < half) return 0;
        return sticky ? 1 : 0;                  /* tie, q = 0 is even */
    }
    uint64_t q = m >> sh;
    uint64_t rem = m & (((uint64_t)1 << sh) - 1);
    uint64_t half = (uint64_t)1 << (sh - 1);
    if (rem > half || (rem == half && (sticky || (q & 1)))) q += 1;
    return q;
}

static uint32_t encode_dyadic(const zfmt *f, const uint64_t w[ZACC_LIMBS], int scale, int negative,
                              int sticky) {
    if (mag_is_zero(w)) return negative ? Z_SIGN : 0u;
    int sc = scale;
    int st = sticky;
    uint64_t m64 = mag_collapse(w, &sc, &st);
    if (!m64) return negative ? Z_SIGN : 0u;
    int E = 63 - __builtin_clzll(m64) + sc;     /* floor(log2 |v|) */
    const uint32_t sign = negative ? Z_SIGN : 0u;
    const uint32_t inf_code = (2u << PAYLOAD) | ((uint32_t)(128 - f->m) << LARGE_M) | sign;
    if (E >= 128) return inf_code;

    if (E < 0) {
        if (E + SMALL_BIAS <= 0) {
            uint64_t q = round_to_grid(m64, sc, st, -(SMALL_BIAS + SMALL_M - 1));
            if (q >= ((uint64_t)1 << SMALL_M)) return sign | (1u << SMALL_M);
            return sign | (uint32_t)q;
        }
        int e = E + SMALL_BIAS;
        uint64_t q = round_to_grid(m64, sc, st, E - SMALL_M);
        uint64_t mm = q - ((uint64_t)1 << SMALL_M);
        if (mm == ((uint64_t)1 << SMALL_M)) { e += 1; mm = 0; }
        if (e >= SMALL_BIAS) return sign | (1u << PAYLOAD);
        return sign | ((uint32_t)e << SMALL_M) | (uint32_t)mm;
    }
    if (E < f->m) {
        /* the payload stores (value - 1) * 2^k, so the implicit 1 has to come back out */
        uint64_t q = round_to_grid(m64, sc, st, -f->k);
        uint64_t top = ((uint64_t)1 << f->m) << f->k;           /* q that means the value 2^m */
        if (q >= top) return sign | (2u << PAYLOAD);            /* rounds up to 2^m */
        return sign | (1u << PAYLOAD) | (uint32_t)(q - ((uint64_t)1 << f->k));
    }
    int e = E - f->m;
    if (e > 127 - f->m) return inf_code;
    uint64_t q = round_to_grid(m64, sc, st, e + f->m - LARGE_M);
    uint64_t mm = q - ((uint64_t)1 << LARGE_M);
    if (mm == ((uint64_t)1 << LARGE_M)) { e += 1; mm = 0; }
    if (e > 127 - f->m) return inf_code;
    return sign | (2u << PAYLOAD) | ((uint32_t)e << LARGE_M) | (uint32_t)mm;
}

/* ---------------------------------------------------------------- decode */

enum { ZK_FINITE = 0, ZK_INF = 1, ZK_NAN = 2 };

/* code -> exact value (-1)^neg * mag * 2^scale */
static int split_code(const zfmt *f, uint32_t code, uint64_t *mag, int *scale) {
    uint32_t mode = (code >> PAYLOAD) & 3u;
    uint32_t payload = code & ((1u << PAYLOAD) - 1u);
    if (mode == 3u) return ZK_NAN;
    if (mode == 1u) {
        uint64_t steps = ((uint64_t)((1u << f->m) - 1)) << f->k;
        uint64_t p = payload;
        if (p >= steps) p = steps - 1;           /* non-canonical: pinned like the decoder does */
        *mag = ((uint64_t)1 << f->k) + p;
        *scale = -f->k;
        return ZK_FINITE;
    }
    if (mode == 0u) {
        uint32_t e = payload >> SMALL_M;
        uint32_t m = payload & ((1u << SMALL_M) - 1u);
        if (e >= SMALL_BIAS) {
            /* non-canonical: the decoder pins it to 1 - 2^-(SMALL_M+1), the top of the mode */
            *mag = ((uint64_t)1 << (SMALL_M + 1)) - 1;
            *scale = -(SMALL_M + 1);
            return ZK_FINITE;
        }
        if (e == 0) {
            *mag = m;
            *scale = -(SMALL_BIAS + SMALL_M - 1);
            return ZK_FINITE;
        }
        *mag = ((uint64_t)1 << SMALL_M) + m;
        *scale = (int)e - SMALL_BIAS - SMALL_M;
        return ZK_FINITE;
    }
    uint32_t e = payload >> LARGE_M;
    uint32_t m = payload & ((1u << LARGE_M) - 1u);
    if ((int)e > 127 - f->m) return ZK_INF;
    *mag = ((uint64_t)1 << LARGE_M) + m;
    *scale = (int)e + f->m - LARGE_M;
    return ZK_FINITE;
}

uint32_t z_neg(uint32_t code) { return (code ^ Z_SIGN) & 0xFFFFFFFFu; }

/* ---------------------------------------------------------------- add / sub */

uint32_t z_add(const zfmt *f, uint32_t a, uint32_t b) {
    uint64_t ma = 0, mb = 0;
    int sa = 0, sb = 0;
    int ka = split_code(f, a, &ma, &sa);
    int kb = split_code(f, b, &mb, &sb);
    int na = (int)(a >> 31), nb = (int)(b >> 31);
    if (ka == ZK_NAN || kb == ZK_NAN) return Z_NAN_CODE;
    if (ka == ZK_INF && kb == ZK_INF) {
        if (na != nb) return Z_NAN_CODE;
        return (2u << PAYLOAD) | ((uint32_t)(128 - f->m) << LARGE_M) | (na ? Z_SIGN : 0u);
    }
    if (ka == ZK_INF) return (2u << PAYLOAD) | ((uint32_t)(128 - f->m) << LARGE_M) | (na ? Z_SIGN : 0u);
    if (kb == ZK_INF) return (2u << PAYLOAD) | ((uint32_t)(128 - f->m) << LARGE_M) | (nb ? Z_SIGN : 0u);

    uint64_t R[ZACC_LIMBS];
    int neg;
    if (sa == sb) {
        /* same scale, which is the common case inside the zone: 30-bit significands, so the sum
         * stays inside one word and the bignum machinery is not needed */
        mag_zero(R);
        if (na == nb) {
            R[0] = ma + mb;
            neg = na;
        } else if (ma == mb) {
            return (na & nb) ? Z_SIGN : 0u;
        } else if (ma > mb) {
            R[0] = ma - mb;
            neg = na;
        } else {
            R[0] = mb - ma;
            neg = nb;
        }
        return encode_dyadic(f, R, sa, neg, 0);
    }
    int s = sa < sb ? sa : sb;
    uint64_t A[ZACC_LIMBS], B[ZACC_LIMBS];
    mag_from_u64(A, ma, sa - s);
    mag_from_u64(B, mb, sb - s);
    if (na == nb) {
        R[0] = 0;
        for (int i = 0; i < ZACC_LIMBS; i++) R[i] = A[i];
        mag_add(R, B);
        neg = na;
    } else {
        int cmp = mag_cmp(A, B);
        if (cmp == 0) {
            /* (+0) + (-0) = +0: only two negative zeros keep the sign */
            return (na & nb) ? Z_SIGN : 0u;
        }
        if (cmp > 0) { mag_sub(A, B); neg = na; }
        else { mag_sub(B, A); neg = nb; }
        for (int i = 0; i < ZACC_LIMBS; i++) R[i] = cmp > 0 ? A[i] : B[i];
    }
    return encode_dyadic(f, R, s, neg, 0);
}

uint32_t z_sub(const zfmt *f, uint32_t a, uint32_t b) { return z_add(f, a, z_neg(b)); }

/* ---------------------------------------------------------------- mul / div */

uint32_t z_mul(const zfmt *f, uint32_t a, uint32_t b) {
    uint64_t ma = 0, mb = 0;
    int sa = 0, sb = 0;
    int ka = split_code(f, a, &ma, &sa);
    int kb = split_code(f, b, &mb, &sb);
    int sign = (int)((a ^ b) >> 31);
    if (ka == ZK_NAN || kb == ZK_NAN) return Z_NAN_CODE;
    if (ka == ZK_INF || kb == ZK_INF) {
        /* inf * 0 is NaN; an infinite operand carries no significand, so check the kinds */
        int zero_other = (ka == ZK_INF) ? (kb == ZK_FINITE && mb == 0)
                                        : (kb == ZK_INF && ma == 0);
        if (zero_other) return Z_NAN_CODE;
        return (2u << PAYLOAD) | ((uint32_t)(128 - f->m) << LARGE_M) | (sign ? Z_SIGN : 0u);
    }
    u128 prod = (u128)ma * mb;
    uint64_t R[ZACC_LIMBS];
    mag_zero(R);
    R[0] = (uint64_t)prod;
    R[1] = (uint64_t)(prod >> 64);
    return encode_dyadic(f, R, sa + sb, sign, 0);
}

uint32_t z_div(const zfmt *f, uint32_t a, uint32_t b) {
    uint64_t ma = 0, mb = 0;
    int sa = 0, sb = 0;
    int ka = split_code(f, a, &ma, &sa);
    int kb = split_code(f, b, &mb, &sb);
    int sign = (int)((a ^ b) >> 31);
    if (ka == ZK_NAN || kb == ZK_NAN) return Z_NAN_CODE;
    if (ka == ZK_INF && kb == ZK_INF) return Z_NAN_CODE;
    if (ka == ZK_INF) return (2u << PAYLOAD) | ((uint32_t)(128 - f->m) << LARGE_M) | (sign ? Z_SIGN : 0u);
    if (kb == ZK_INF) return sign ? Z_SIGN : 0u;
    if (mb == 0) {
        if (ma == 0) return Z_NAN_CODE;
        return (2u << PAYLOAD) | ((uint32_t)(128 - f->m) << LARGE_M) | (sign ? Z_SIGN : 0u);
    }
    if (ma == 0) return sign ? Z_SIGN : 0u;
    /* 64 significant quotient bits plus an exact remainder for the sticky bit */
    int bl_a = 64 - __builtin_clzll(ma), bl_b = 64 - __builtin_clzll(mb);
    int t = 63 + bl_b - bl_a;   /* quotient in (2^62, 2^64): it fits, and it keeps the sticky exact */
    if (t < 0) t = 0;
    u128 num = (u128)ma << t;
    uint64_t q = (uint64_t)(num / mb);
    uint64_t rem = (uint64_t)(num % mb);
    uint64_t R[ZACC_LIMBS];
    mag_zero(R);
    R[0] = q;
    return encode_dyadic(f, R, sa - sb - t, sign, rem != 0);
}

/* ---------------------------------------------------------------- fused multiply-add */

uint32_t z_fma(const zfmt *f, uint32_t a, uint32_t b, uint32_t c) {
    uint64_t ma = 0, mb = 0, mc = 0;
    int sa = 0, sb = 0, sc = 0;
    int ka = split_code(f, a, &ma, &sa);
    int kb = split_code(f, b, &mb, &sb);
    int kc = split_code(f, c, &mc, &sc);
    if (ka == ZK_NAN || kb == ZK_NAN || kc == ZK_NAN) return Z_NAN_CODE;
    int ps = (int)((a ^ b) >> 31);
    const uint32_t sign = (uint32_t)ps ? Z_SIGN : 0u;
    const uint32_t inf_code = (2u << PAYLOAD) | ((uint32_t)(128 - f->m) << LARGE_M) | sign;
    if (ka == ZK_INF || kb == ZK_INF) {
        if (ka == ZK_INF && kb == ZK_FINITE && mb == 0) return Z_NAN_CODE;   /* inf * 0 */
        if (kb == ZK_INF && ka == ZK_FINITE && ma == 0) return Z_NAN_CODE;
        if (kc == ZK_INF && (int)(c >> 31) != ps) return Z_NAN_CODE;        /* inf - inf */
        return inf_code;
    }
    if (kc == ZK_INF) {
        return (2u << PAYLOAD) | ((uint32_t)(128 - f->m) << LARGE_M) | (c & Z_SIGN);
    }
    if ((ma == 0 || mb == 0) && mc == 0) {
        /* both contributions are zero, so the exact result is a zero and its sign is the one rule
         * the accumulator (which ignores zero terms) cannot see */
        int zero_sign = ps & (int)(c >> 31);
        return zero_sign ? Z_SIGN : 0u;
    }
    zacc acc;
    zacc_init(&acc, f);
    zacc_add_product(&acc, a, b);
    zacc_add(&acc, c);
    return zacc_finish(&acc);
}

/* ---------------------------------------------------------------- accumulation */

/* The accumulator is fixed point at 2^-294: the smallest product of two Z values is 2^-294 and the
 * largest is below 2^268, so 12 limbs hold every dot product with room for 2^60 terms. A fixed base
 * means an add is one shifted insertion and nothing already accumulated ever moves. */
#define ZACC_BASE (-2 * (SMALL_BIAS + SMALL_M - 1))

void zacc_init(zacc *acc, const zfmt *f) {
    acc->f = f;
    mag_zero(acc->pos);
    mag_zero(acc->neg);
    acc->scale = ZACC_BASE;
    acc->empty = 1;
    acc->inf_pos = acc->inf_neg = acc->nan = 0;
}

void zacc_add_product(zacc *acc, uint32_t a, uint32_t b) {
    uint64_t ma = 0, mb = 0;
    int sa = 0, sb = 0;
    int ka = split_code(acc->f, a, &ma, &sa);
    int kb = split_code(acc->f, b, &mb, &sb);
    int sign = (int)((a ^ b) >> 31);
    if (ka == ZK_NAN || kb == ZK_NAN) { acc->nan = 1; return; }
    if (ka == ZK_INF || kb == ZK_INF) {
        int zero_other = (ka == ZK_INF) ? (kb == ZK_FINITE && mb == 0)
                                        : (kb == ZK_INF && ma == 0);
        if (zero_other) { acc->nan = 1; return; }
        if (sign) acc->inf_neg = 1; else acc->inf_pos = 1;
        return;
    }
    u128 prod = (u128)ma * mb;
    if (!prod) return;
    uint64_t lo = (uint64_t)prod, hi = (uint64_t)(prod >> 64);
    uint64_t *dst = sign ? acc->neg : acc->pos;
    int shift = sa + sb - ZACC_BASE;
    acc->empty = 0;
    mag_add_u64_shifted(dst, lo, shift);
    mag_add_u64_shifted(dst, hi, shift + 64);
}

void zacc_add(zacc *acc, uint32_t code) {
    uint64_t m = 0;
    int s = 0;
    int k = split_code(acc->f, code, &m, &s);
    if (k == ZK_NAN) { acc->nan = 1; return; }
    if (k == ZK_INF) {
        if (code >> 31) acc->inf_neg = 1; else acc->inf_pos = 1;
        return;
    }
    if (!m) return;
    uint64_t *dst = (code >> 31) ? acc->neg : acc->pos;
    acc->empty = 0;
    mag_add_u64_shifted(dst, m, s - ZACC_BASE);
}

uint32_t zacc_finish(const zacc *acc) {
    const zfmt *f = acc->f;
    if (acc->nan) return Z_NAN_CODE;
    if (acc->inf_pos && acc->inf_neg) return Z_NAN_CODE;
    if (acc->inf_pos)
        return (2u << PAYLOAD) | ((uint32_t)(128 - f->m) << LARGE_M);
    if (acc->inf_neg)
        return (2u << PAYLOAD) | ((uint32_t)(128 - f->m) << LARGE_M) | Z_SIGN;
    int cmp = mag_cmp(acc->pos, acc->neg);
    if (cmp == 0) return 0u;                        /* a zero total is +0 */
    /* the two halves are kept apart while accumulating, so the difference is the result */
    uint64_t diff[ZACC_LIMBS];
    const uint64_t *big = cmp > 0 ? acc->pos : acc->neg;
    const uint64_t *small = cmp > 0 ? acc->neg : acc->pos;
    for (int i = 0; i < ZACC_LIMBS; i++) diff[i] = big[i];
    mag_sub(diff, small);
    return encode_dyadic(f, diff, acc->scale, cmp > 0 ? 0 : 1, 0);
}

uint32_t z_sum(const zfmt *f, const uint32_t *codes, size_t n) {
    zacc acc;
    zacc_init(&acc, f);
    for (size_t i = 0; i < n; i++) zacc_add(&acc, codes[i]);
    return zacc_finish(&acc);
}

uint32_t z_dot(const zfmt *f, const uint32_t *x, const uint32_t *y, size_t n) {
    zacc acc;
    zacc_init(&acc, f);
    for (size_t i = 0; i < n; i++) zacc_add_product(&acc, x[i], y[i]);
    return zacc_finish(&acc);
}

uint32_t z_dot_naive(const zfmt *f, const uint32_t *x, const uint32_t *y, size_t n) {
    uint32_t acc = 0;
    for (size_t i = 0; i < n; i++) acc = z_add(f, acc, z_mul(f, x[i], y[i]));
    return acc;
}
