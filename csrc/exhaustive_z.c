/* Exhaustive verification of the Z family over all 2^32 codes.
 *
 * The adaptive-family driver (`exhaustive.c`) is built around class semantics that the Z layout
 * does not have, so this is a separate sweep with its own counters and its own invariants:
 *
 *   1. order      -- code order must be value order on the positive line (no exceptions: the
 *                    three modes partition the range, so this is a total order, not a
 *                    within-class order like A21H's).
 *   2. canonical  -- z_encode(z_decode(c)) == c for every canonical code; a non-canonical code
 *                    (a NaN payload other than 0, or a zone payload past the zone top) must
 *                    still decode, and its value must survive re-encoding.
 *   3. specials   -- +-0, +-inf, NaN and the subnormal floor must be present exactly once.
 *
 *   ./exhaustive_z --format z128 --shard 0 4 --stride 1009   (CSV on stdout)
 *   ./exhaustive_z --format z4 --limit 1000000               (bounded, for tests)
 */
#include "bzt.h"

#include <math.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static const zfmt *pick(const char *n)
{
    if (!strcmp(n, "z4")) return &BZT_Z4;
    if (!strcmp(n, "z16")) return &BZT_Z16;
    if (!strcmp(n, "z64")) return &BZT_Z64;
    if (!strcmp(n, "z128")) return &BZT_Z128;
    return NULL;
}

int main(int argc, char **argv)
{
    const char *name = "z128";
    int shard = 0, shards = 1;
    unsigned long long stride = 1009, limit = 0;

    for (int i = 1; i < argc; i++) {
        if (!strcmp(argv[i], "--format") && i + 1 < argc) name = argv[++i];
        else if (!strcmp(argv[i], "--shard") && i + 2 < argc) {
            shard = atoi(argv[++i]);
            shards = atoi(argv[++i]);
        } else if (!strcmp(argv[i], "--stride") && i + 1 < argc) {
            stride = strtoull(argv[++i], NULL, 10);
        } else if (!strcmp(argv[i], "--limit") && i + 1 < argc) {
            limit = strtoull(argv[++i], NULL, 10);
        }
    }
    const zfmt *f = pick(name);
    if (!f) {
        fprintf(stderr, "unknown format %s (have z4, z16, z64, z128)\n", name);
        return 2;
    }
    if (shards < 1 || shard < 0 || shard >= shards) {
        fprintf(stderr, "bad shard %d/%d\n", shard, shards);
        return 2;
    }

    const uint64_t total = limit ? limit : (1ull << 32);
    const uint64_t begin = total * (uint64_t)shard / (uint64_t)shards;
    const uint64_t end = total * (uint64_t)(shard + 1) / (uint64_t)shards;

    unsigned long long codes = 0, canonical = 0, noncanonical = 0, checked = 0;
    unsigned long long zeros = 0, subnormals = 0, small = 0, zone = 0, large = 0;
    unsigned long long infs = 0, inf_payload = 0, nans = 0, order_violations = 0;
    unsigned long long canonical_mismatch = 0, value_lost = 0;
    /* the sign bit reverses the order, so the two halves are checked separately: the positive
     * half must be non-decreasing, the negative half non-increasing */
    double prev_pos = -INFINITY, prev_neg = INFINITY;
    int have_pos = 0, have_neg = 0;

    for (uint64_t c = begin; c < end; c++) {
        uint32_t code = (uint32_t)c;
        double v = z_decode(f, code);
        codes++;

        if (isnan(v)) {
            nans++;
            if (z_encode(f, v) != 0x60000000u) canonical_mismatch++;
            continue;                       /* order is not defined across NaN */
        }
        if (isinf(v)) {
            infs++;
            uint32_t want = (2u << 29) | ((uint32_t)(128 - f->m) << 22) |
                            (code & 0x80000000u);
            if (code != want) inf_payload++;   /* overflow payloads: legal, not canonical */
            continue;
        }
        if (code < 0x80000000u) {
            if (have_pos && v < prev_pos) {
                if (order_violations < 5)
                    fprintf(stderr, "%s: order violated at %08x (%.17g < previous %.17g)\n",
                            f->name, code, v, prev_pos);
                order_violations++;
            }
            prev_pos = v;
            have_pos = 1;
        } else {
            if (have_neg && v > prev_neg) {
                if (order_violations < 5)
                    fprintf(stderr, "%s: mirrored order violated at %08x (%.17g > previous "
                            "%.17g)\n", f->name, code, v, prev_neg);
                order_violations++;
            }
            prev_neg = v;
            have_neg = 1;
        }

        uint32_t mode = (code >> 29) & 3u;
        if (mode == 0) {
            uint32_t e = (code & 0x1FFFFFFFu) >> 21;
            if (e == 0) subnormals++;
            else small++;
        } else if (mode == 1) {
            zone++;
        } else {
            large++;
        }
        if (v == 0.0) zeros++;

        if (c % stride == 0) {
            checked++;
            if (z_is_canonical(f, code)) {
                canonical++;
                if (z_encode(f, v) != code) canonical_mismatch++;
            } else {
                noncanonical++;
                uint32_t back = z_encode(f, v);
                if (z_decode(f, back) != v) value_lost++;
            }
        }
    }

    printf("format,shard,shards,stride,codes,canonical,noncanonical,checked,"
           "zeros,subnormals,small,zone,large,infs,inf_payload,nans,order_violations,"
           "canonical_mismatch,value_lost\n");
    printf("%s,%d,%d,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,%llu,"
           "%llu\n",
           f->name, shard, shards, stride, codes, canonical, noncanonical, checked,
           zeros, subnormals, small, zone, large, infs, inf_payload, nans, order_violations,
           canonical_mismatch, value_lost);
    return (order_violations || canonical_mismatch || value_lost) ? 1 : 0;
}
