/* Exact-then-round arithmetic for the Z family.
 *
 * Every operation decodes the operands to exact dyadics (integer significand times a power of
 * two), computes the exact result in fixed-size bignums, and rounds once through the same rule the
 * encoder uses (nearest, ties to even). So each op is correctly rounded, and z_dot / z_sum keep
 * that bound for any length because the accumulation is exact.
 *
 * The Python reference (modules/numeric/zfamily.py) is the definition. This file must reproduce its
 * codes bit for bit (tests/test_c_zarith.py).
 */
#ifndef BZT_ZARITH_H
#define BZT_ZARITH_H

#include <stddef.h>
#include <stdint.h>

#include "bzt.h"

/* 12 limbs = 768 bits: a dot product spans 2*147 + 2*105 + 58 = 562 bits, plus 60 bits of
 * accumulation headroom, plus slack. */
#define ZACC_LIMBS 12

uint32_t z_neg(uint32_t code);
uint32_t z_add(const zfmt *f, uint32_t a, uint32_t b);
uint32_t z_sub(const zfmt *f, uint32_t a, uint32_t b);
uint32_t z_mul(const zfmt *f, uint32_t a, uint32_t b);
uint32_t z_div(const zfmt *f, uint32_t a, uint32_t b);
/* a*b + c with one rounding: 0.5 ulp, for loops that cannot afford the exact accumulator */
uint32_t z_fma(const zfmt *f, uint32_t a, uint32_t b, uint32_t c);

uint32_t z_sum(const zfmt *f, const uint32_t *codes, size_t n);
uint32_t z_dot(const zfmt *f, const uint32_t *x, const uint32_t *y, size_t n);
uint32_t z_dot_naive(const zfmt *f, const uint32_t *x, const uint32_t *y, size_t n);

typedef struct {
    const zfmt *f;
    uint64_t pos[ZACC_LIMBS];
    uint64_t neg[ZACC_LIMBS];
    int scale;
    int empty;
    int inf_pos, inf_neg, nan;
} zacc;

void zacc_init(zacc *acc, const zfmt *f);
void zacc_add(zacc *acc, uint32_t code);
void zacc_add_product(zacc *acc, uint32_t a, uint32_t b);
uint32_t zacc_finish(const zacc *acc);

#endif
