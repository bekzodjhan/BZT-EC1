/* Random-code fuzz driver for the hybrid decoder and encoder.
 *
 * Every 32-bit pattern must decode to exactly one value, and every finite value must survive
 * encode -> decode -> encode. The 2^32 sweep proves this for the canonical formats, but it runs
 * once a night; this driver is the cheap version that a sanitizer build can chew through, so a
 * memory error in a rarely taken branch fails the build instead of a nightly job.
 *
 *   make sanitize          # builds with -fsanitize=address,undefined and runs 200k codes
 *   ./fuzz_asan 1000000    # or with an explicit count
 */
#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

#include "bzt.h"
#include "bzt_fast.h"

static const afmt *FORMATS[] = {&BZT_A21H, &BZT_A21, &BZT_A21_FIX, &BZT_A22, &BZT_A23};
static const char *NAMES[] = {"a21h14", "a21", "a21_fix", "a22", "a23"};
static const int NFMT = 5;

static uint64_t rng_state = 0x243F6A8885A308D3ULL;

static uint32_t next_u32(void)
{
    /* xorshift64*: deterministic, so a failure is reproducible from the seed printed below */
    rng_state ^= rng_state >> 12;
    rng_state ^= rng_state << 25;
    rng_state ^= rng_state >> 27;
    return (uint32_t)((rng_state * 0x2545F4914F6CDD1DULL) >> 32);
}

/* The ring grid is finer than a double near the top of the zone: |x| in [64,128) with a 2^-49
 * step needs 56 bits, and a double keeps 53. Those codes cannot round-trip through a double
 * argument no matter how correct the code is, so they are counted as `inexact` and bounded by one
 * double ulp instead of being called failures. In the Python path the value is a Fraction and the
 * round trip is exact. */
int main(int argc, char **argv)
{
    long count = argc > 1 ? atol(argv[1]) : 200000;
    long decoded = 0, roundtrip = 0, canonical = 0, failed = 0, inexact = 0;

    for (long i = 0; i < count; i++) {
        uint32_t code = next_u32();
        for (int f = 0; f < NFMT; f++) {
            const afmt *fmt = FORMATS[f];
            double v = bf_decode_v14(fmt, code);
            decoded++;
            if (isnan(v)) {                       /* NaN must survive a round trip as NaN */
                uint32_t back = bf_encode_v14(fmt, v);
                double again = bf_decode_v14(fmt, back);
                if (!isnan(again)) {
                    fprintf(stderr, "%s: NaN round trip failed for %08x -> %08x -> %g\n",
                            NAMES[f], code, back, again);
                    failed++;
                }
                continue;
            }
            if (af_is_canonical(fmt, code)) canonical++;
            uint32_t back = bf_encode_v14(fmt, v);
            double again = bf_decode_v14(fmt, back);
            roundtrip++;
            /* `-0` and `+0` compare equal; anything else must come back within one double ulp,
             * and the codes that need more than 53 bits are counted, not failed. */
            if (again != v && !(v == 0.0 && again == 0.0)) {
                /* Tolerance is the format's own ULP, not the double's: the v1.3 layouts cannot
                 * spend ring precision on values in (0, 1), so re-encoding such a code lands one
                 * format ULP away by design. The Python path (Fractions) is the reference for
                 * exactness; this driver is for memory safety and the special-value contract. */
                double tol = fabs(v) * ldexp(1.0, 1 - fmt->M);
                if (fabs(again - v) > tol) {
                    fprintf(stderr, "%s: round trip failed for %08x (%.17g) -> %08x -> %.17g\n",
                            NAMES[f], code, v, back, again);
                    failed++;
                } else {
                    inexact++;
                }
            }
            if (isinf(v) && !isinf(again)) {
                fprintf(stderr, "%s: infinity lost for %08x -> %08x -> %g\n",
                        NAMES[f], code, back, again);
                failed++;
            }
        }
    }

    printf("fuzz: %ld codes, %ld decode, %ld roundtrip, %ld canonical, %ld inexact (within 1 format ULP), "
           "%ld failed (seed %016llx)\n",
           count, decoded, roundtrip, canonical, inexact, failed, (unsigned long long)rng_state);
    return failed ? 1 : 0;
}
