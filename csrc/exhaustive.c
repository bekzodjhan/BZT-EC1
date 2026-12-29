/* Exhaustive verification over all 2^32 codes of the adaptive formats.
 *
 * Full range, every code: decodes without a trap, obeys its class contract, and is monotone
 * in code order inside its class (the only ordering claim the format makes, see SPEC §8).
 * Canonicality (`encode(decode(c)) == c`) is checked on every `--stride`-th code, because it
 * needs the encoder, which is the expensive side.
 *
 *   ./exhaustive --format a21 --shard 0 4 --stride 61      (one shard, CSV on stdout)
 *   python3 ../benchmarks/exhaustive.py                    (driver, all shards in parallel)
 */
#include "bzt.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "bzt_fast.h"

/* v1 hybrids: the reference decoder plus the two ring grids behind one class field */
static const afmt A21H_N9 = {"a21h_n9", 10, 19, 9, 20, 0, 5, 511, 1023};
static int g_hybrid;
static int g_v14;   /* v1.4: class 10 is the uniform grid for every payload */

static uint32_t enc_any(const afmt *f, double x)
{
    if (g_v14) return bf_encode_v14(f, x);
    return g_hybrid ? bf_encode_hybrid(f, x) : af_encode(f, x);
}

static double dec_any(const afmt *f, uint32_t code)
{
    if (g_v14) return bf_decode_v14(f, code);
    return g_hybrid ? bf_decode_hybrid(f, code) : af_decode(f, code);
}

typedef struct {
    unsigned long long codes, canonical, noncanonical, redundant_zero, ring_zero,
                       body_in_zone, reserved_body, inf_payload, nan_codes,
                       checked_canonical, below_double_resolution, ring_uniform,
                       value_lost;
} counters;

static const afmt *by_name(const char *n)
{
    if (!strcmp(n, "a21")) return &BZT_A21;
    if (!strcmp(n, "a21_fix")) return &BZT_A21_FIX;
    if (!strcmp(n, "a22")) return &BZT_A22;
    if (!strcmp(n, "a23")) return &BZT_A23;
    if (!strcmp(n, "a21h")) { g_hybrid = 1; return &BZT_A21H; }
    if (!strcmp(n, "a21h_n9")) { g_hybrid = 1; return &A21H_N9; }
    if (!strcmp(n, "a21h14")) { g_hybrid = 1; g_v14 = 1; return &BZT_A21H; }
    if (!strcmp(n, "a21h14_n9")) { g_hybrid = 1; g_v14 = 1; return &A21H_N9; }
    return NULL;
}

static void scan(const afmt *f, uint64_t lo, uint64_t hi, uint64_t stride, counters *c)
{
    memset(c, 0, sizeof(*c));
    /* Ordering claim (SPEC §8): for the sign-magnitude key `sign ? ~code : code | 2^31`
     * the decoded value is non-decreasing. Sweeping raw codes therefore means: ascending
     * on the positive half, descending on the negative half, and restarting per class. */
    double prev[2][4];
    int have_prev[2][4] = {{0}};
    for (int sgn = 0; sgn < 2; sgn++)
        for (int cls = 0; cls < 4; cls++) prev[sgn][cls] = 0.0;
    for (uint64_t code = lo; code < hi; code++) {
        double v = dec_any(f, (uint32_t)code);
        c->codes++;
        unsigned cls = (unsigned)(code >> 29) & 3u;
        unsigned sgn = (unsigned)(code >> 31) & 1u;
        uint32_t payload = (uint32_t)code & ((1u << 29) - 1);
        if (cls == BZT_NAN) {
            c->nan_codes++;
            if (!isnan(v)) {
                fprintf(stderr, "NaN class decoded non-NaN: %08llx\n", (unsigned long long)code);
                exit(1);
            }
            continue;
        }
        if (cls == BZT_INF) {
            /* plain formats: class 10 is infinity, every other payload is reserved.
             * hybrids: class 10 is the uniform ring and only payload 0 is infinity. */
            if (g_hybrid && (g_v14 || payload)) {
                if (!isfinite(v)) {
                    fprintf(stderr, "%s: uniform ring decoded non-finite at %08llx\n", f->name,
                            (unsigned long long)code);
                    exit(1);
                }
                c->ring_uniform++;
            } else {
                if (!isinf(v)) {
                    fprintf(stderr, "INF class decoded finite: %08llx\n",
                            (unsigned long long)code);
                    exit(1);
                }
                if (payload) c->inf_payload++;
                continue;
            }
        }
        if (!isfinite(v)) {
            if (cls != BZT_BODY || (payload >> f->M) != (unsigned)f->emax) {
                fprintf(stderr, "%s: unexpected infinity at %08llx\n", f->name,
                        (unsigned long long)code);
                exit(1);
            }
            c->reserved_body++;
            have_prev[sgn][cls] = 0;             /* infinity closes the ordered run */
            continue;
        }
        if (have_prev[sgn][cls]) {
            int bad = sgn ? (v > prev[sgn][cls]) : (v < prev[sgn][cls]);
            if (bad) {
                fprintf(stderr, "%s: monotonicity violated at %08llx (%.17g vs previous %.17g)\n",
                        f->name, (unsigned long long)code, v, prev[sgn][cls]);
                exit(1);
            }
        }
        if (g_hybrid) {                       /* class field groups codes by grid, not by value */
            prev[sgn][cls] = v;
            have_prev[sgn][cls] = 1;
            goto canonical;
        }
        prev[sgn][cls] = v;
        have_prev[sgn][cls] = 1;
    canonical:;
        if (cls == BZT_RING && (payload >> f->F) == 0) { c->ring_zero++; continue; }
        if (g_hybrid && cls == BZT_INF && (payload >> f->F) == 0) { c->ring_zero++; continue; }
        if (cls == BZT_RING || (g_hybrid && cls == BZT_INF)) {
            /* Exact value = n + u. It is canonical in exact arithmetic, but the round trip can
             * only be checked in binary64 when every bit of that sum fits in 53 bits:
             *   highest bit of n (b-1) down to the lowest set bit of u.
             * This is the general form of limitation L-3 (the finest hull binades of a large
             * nucleus are finer than a double). */
            unsigned n = payload >> f->F;
            unsigned r = payload & ((1u << f->F) - 1);
            int b = 0;
            if (n) { int t = n; while (t) { b++; t >>= 1; } }
            /* class 00 is the hull grid and class 10 the uniform grid in a hybrid */
            int grid = g_hybrid ? (cls == BZT_RING ? 1 : 0) : f->grid;
            int low;
            if (grid == 0) {
                low = f->F;                                  /* u = r * 2^-F */
            } else {
                int K = f->F - 1, m2 = K - f->hull_s;
                unsigned side = r >> K;
                unsigned j = r & ((1u << K) - 1);
                if (side) j = (1u << K) - 1 - j;
                int g = ((1 << f->hull_s) - 1) - (int)(j >> m2);
                low = g + 2 + m2;
            }
            if (b - 1 + low >= 53) {
                c->below_double_resolution++;
                continue;
            }
        }
        if (cls == BZT_BODY) {
            double a = fabs(v);
            if (a >= 1.0 && a < ldexp(1.0, f->N)) { c->body_in_zone++; continue; }
        }
        if (stride > 1 && ((code - lo) % stride) != 0) continue;
        c->checked_canonical++;
        if (enc_any(f, v) == (uint32_t)code) c->canonical++;
        else if (v == 0.0) {
            /* BODY with scale 0 and fraction 0 also decodes to zero: a legal but redundant
             * encoding of +/-0. Counted separately from a real canonicality defect. */
            c->redundant_zero++;
        } else {
            /* a duplicate must still carry the same value: decode(encode(v)) == v */
            double v2 = dec_any(f, enc_any(f, v));
            if (!(v2 == v || (isnan(v) && isnan(v2)))) c->value_lost++;
            if (c->noncanonical < 3)
                fprintf(stderr, "%s: non-canonical code %08llx (value %.17g -> %08x)\n",
                        f->name, (unsigned long long)code, v, enc_any(f, v));
            c->noncanonical++;
        }
    }
}

int main(int argc, char **argv)
{
    const char *name = "a21";
    int shard = 0, shards = 1;
    uint64_t stride = 1;
    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--format") && i + 1 < argc) name = argv[++i];
        else if (!strcmp(argv[i], "--shard") && i + 2 < argc) { shard = atoi(argv[++i]); shards = atoi(argv[++i]); }
        else if (!strcmp(argv[i], "--stride") && i + 1 < argc) stride = strtoull(argv[++i], NULL, 10);
    }
    const afmt *f = by_name(name);
    if (!f) { fprintf(stderr, "unknown format %s\n", name); return 2; }
    uint64_t per = (1ull << 32) / (uint64_t)shards;
    uint64_t lo = (uint64_t)shard * per;
    uint64_t hi = (shard == shards - 1) ? (1ull << 32) : lo + per;
    counters c;
    scan(f, lo, hi, stride, &c);
    printf("format,shard,shards,stride,codes,canonical,noncanonical,redundant_zero,"
           "checked_canonical,below_double_resolution,ring_zero,body_in_zone,reserved_body,"
           "inf_payload,nan_codes,ring_uniform,value_lost\n");
    printf("%s,%d,%d,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,"
           "%llu\n",
           g_v14 ? (f->N == 9 ? "a21h14_n9" : "a21h14") : f->name,
           shard, shards, (unsigned long long)stride, c.codes, c.canonical, c.noncanonical,
           c.redundant_zero, c.checked_canonical, c.below_double_resolution, c.ring_zero,
           c.body_in_zone, c.reserved_body, c.inf_payload, c.nan_codes, c.ring_uniform,
           c.value_lost);
    return 0;
}
