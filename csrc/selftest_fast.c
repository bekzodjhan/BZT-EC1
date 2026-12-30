/* Fast path vs the readable reference and vs the Python vectors.
 *   1) Python vector file on stdin (same format as selftest): must match exactly.
 *   2) random doubles in the interesting ranges: bf_* must equal af_* bit for bit.
 */
#include "bzt.h"
#include "bzt_fast.h"

#include <math.h>
#include <stdio.h>
#include <string.h>

static const afmt *by_name(const char *n)
{
    if (!strcmp(n, "a21")) return &BZT_A21;
    if (!strcmp(n, "a21_fix")) return &BZT_A21_FIX;
    if (!strcmp(n, "a22")) return &BZT_A22;
    if (!strcmp(n, "a23")) return &BZT_A23;
    return NULL;
}

/* Published anchors for the Z family, taken from the Python reference (spec/golden_vectors.csv
 * carries the same values). If a refactor moves any of these, the layout changed. */
static const char *Z_NAMES[] = {"z4", "z16", "z64", "z128"};
static const zfmt *Z_FMTS[] = {&BZT_Z4, &BZT_Z16, &BZT_Z64, &BZT_Z128};
static const double Z_VALUES[] = {0.0, -0.0, 1.0, 1.5, 2.0, 4.0, 128.0};
static const uint32_t Z_ANCHORS[4][7] = {
    {0x00000000u, 0x80000000u, 0x20000000u, 0x24000000u, 0x28000000u, 0x40000000u, 0x41400000u},
    {0x00000000u, 0x80000000u, 0x20000000u, 0x21000000u, 0x22000000u, 0x26000000u, 0x40C00000u},
    {0x00000000u, 0x80000000u, 0x20000000u, 0x20400000u, 0x20800000u, 0x21800000u, 0x40400000u},
    {0x00000000u, 0x80000000u, 0x20000000u, 0x20200000u, 0x20400000u, 0x20C00000u, 0x40000000u},
};
static const uint32_t Z_INF[4] = {0x5F800000u, 0x5F000000u, 0x5E800000u, 0x5E400000u};

static double urand(void);

static long check_z(void)
{
    long bad = 0;
    for (int k = 0; k < 4; k++) {
        const zfmt *f = Z_FMTS[k];
        for (int i = 0; i < 7; i++) {
            uint32_t got = z_encode(f, Z_VALUES[i]);
            if (got != Z_ANCHORS[k][i]) {
                fprintf(stderr, "[z] %s %.17g want %08x got %08x\n",
                        Z_NAMES[k], Z_VALUES[i], Z_ANCHORS[k][i], got);
                bad++;
            }
            if (z_decode(f, got) != Z_VALUES[i] && !(Z_VALUES[i] == 0.0)) {
                fprintf(stderr, "[z] %s %08x did not decode back\n", Z_NAMES[k], got);
                bad++;
            }
        }
        if (z_encode(f, INFINITY) != Z_INF[k] || z_encode(f, -INFINITY) != (Z_INF[k] | 0x80000000u)) {
            fprintf(stderr, "[z] %s infinity anchor wrong\n", Z_NAMES[k]);
            bad++;
        }
        if (z_encode(f, NAN) != 0x60000000u) {
            fprintf(stderr, "[z] %s NaN anchor wrong\n", Z_NAMES[k]);
            bad++;
        }
        /* order + canonicality on 200k random codes, the same contract the full sweep checks */
        double prev = -INFINITY;
        uint32_t start = (uint32_t)(urand() * 2.0e9);
        for (uint32_t i = 0; i < 200000; i++) {
            uint32_t code = start + i;          /* increasing, or the order check is meaningless */
            double v = z_decode(f, code);
            if (isnan(v)) continue;
            if (v < prev) {
                fprintf(stderr, "[z] %s order violated at %08x\n", Z_NAMES[k], code);
                bad++;
                break;
            }
            prev = v;
            if (z_is_canonical(f, code) && z_encode(f, v) != code) {
                fprintf(stderr, "[z] %s canonical code %08x did not re-encode\n", Z_NAMES[k], code);
                bad++;
                break;
            }
        }
    }
    printf("z family: %ld failures\n", bad);
    return bad;
}

static unsigned long long rng_state = 0x243F6A8885A308D3ull;
static double urand(void)
{
    rng_state ^= rng_state << 13; rng_state ^= rng_state >> 7; rng_state ^= rng_state << 17;
    return (double)(rng_state >> 11) / 9007199254740992.0;
}

int main(int argc, char **argv)
{
    (void)argc;
    (void)argv;
    long nvec = 0, bad = 0;
    char name[32];
    unsigned long long bits;
    unsigned code;
    while (scanf("%31s %llx %x", name, &bits, &code) == 3) {
        double x;
        memcpy(&x, &bits, 8);
        const afmt *f = by_name(name);
        if (!f) { fprintf(stderr, "bad format %s\n", name); return 2; }
        unsigned got = bf_encode(f, x);
        if (got != code) {
            if (bad < 10) fprintf(stderr, "[vec] %s x=%.17g want %08x got %08x\n", name, x, code, got);
            bad++;
        }
        double dv = bf_decode(f, (uint32_t)code);
        double rv = af_decode(f, (uint32_t)code);
        if (memcmp(&dv, &rv, 8) != 0) {
            if (bad < 10) fprintf(stderr, "[dec] %s code=%08x fast=%.17g ref=%.17g\n", name, code, dv, rv);
            bad++;
        }
        nvec++;
    }

    long nrand = 0, nbad = 0;
    const afmt *fm[4] = {&BZT_A21, &BZT_A21_FIX, &BZT_A22, &BZT_A23};
    for (int k = 0; k < 4; k++) {
        const afmt *f = fm[k];
        for (long i = 0; i < 400000; i++) {
            double x;
            switch (i % 6) {
            case 0: x = (urand() - 0.5) * 2.0; break;
            case 1: x = (urand() - 0.5) * 256.0; break;
            case 2: x = 1.0 + urand() * 127.0; break;
            case 3: x = floor(urand() * 127.0) + pow(2.0, -urand() * 40.0); break;
            case 4: x = ldexp(urand(), (int)(urand() * 200.0) - 100); break;
            default: x = -(1.0 + urand() * 127.0); break;
            }
            unsigned a = af_encode(f, x), b = bf_encode(f, x);
            if (a != b) {
                if (nbad < 10) fprintf(stderr, "[rnd] %s x=%.17g ref %08x fast %08x (%.17g vs %.17g)\n",
                                       f->name, x, a, b, af_decode(f, a), bf_decode(f, b));
                nbad++;
            }
            if (k == 0) {
                /* the hybrid must never be worse than plain A21 inside its zone */
                unsigned c = bf_encode_hybrid(&BZT_A21H, x);
                double hv = bf_decode_hybrid(&BZT_A21H, c);
                unsigned ca = bf_encode(&BZT_A21, x);
                double av = bf_decode(&BZT_A21, ca);
                double ax = x < 0 ? -x : x;
                if (ax >= 1.0 && ax < 128.0 && fabs(hv - x) > fabs(av - x)) {
                    if (nbad < 10) fprintf(stderr, "[hyb] x=%.17g hybrid err %.3e > a21 err %.3e\n",
                                           x, fabs(hv - x), fabs(av - x));
                    nbad++;
                }
            }
            nrand++;
        }
    }
    printf("vectors=%ld vector_mismatches=%ld random=%ld random_mismatches=%ld\n",
           nvec, bad, nrand, nbad);
    long zbad = check_z();
    return (bad || nbad || zbad) ? 1 : 0;
}
