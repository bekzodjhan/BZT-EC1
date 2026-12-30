/* The Z family in C: z4, z16, z64, z128.
 *
 * Layout (see docs/FORMAT_SPEC.md):
 *   bit 31 sign | bits 30..29 mode | 29 payload bits
 *   mode 00 [0,1)        E(8, bias 127) | m(21)
 *   mode 01 [1,2^m)      1 + p * 2^-k,  p < (2^m-1)*2^k
 *   mode 10 [2^m,2^128)  E'(7) | m(22),  E' <= 127-m
 *   mode 11 NaN
 *
 * Every rounding below is exact in double arithmetic: each scaling is a power of two, and the
 * one subtraction (v - 1) is exact by Sterbenz because v lies in [1,2). Half-to-even is applied
 * on the exact product, so this reproduces the Python encoder bit for bit
 * (`tests/test_c_zfamily.py`).
 */
#include "bzt.h"

#include <math.h>
#include <stdint.h>

const zfmt BZT_Z4 = {"z4", 2, 27};
const zfmt BZT_Z16 = {"z16", 4, 25};
const zfmt BZT_Z64 = {"z64", 6, 23};
const zfmt BZT_Z128 = {"z128", 7, 22};

#define Z_SIGN 0x80000000u
#define Z_MODE_SHIFT 29
#define Z_PAYLOAD_MASK 0x1FFFFFFFu
#define Z_SMALL_M 21
#define Z_SMALL_BIAS 127
#define Z_LARGE_M 22
#define Z_NAN (3u << Z_MODE_SHIFT)

/* round half to even, input exact and non-negative */
static uint32_t round_half_even(double t)
{
    double fl = floor(t);
    double diff = t - fl;
    uint64_t i = (uint64_t)fl;
    if (diff > 0.5) return (uint32_t)(i + 1);
    if (diff < 0.5) return (uint32_t)i;
    return (uint32_t)((i & 1u) ? i + 1 : i);
}

static uint32_t z_inf(const zfmt *f, uint32_t sgn)
{
    return (2u << Z_MODE_SHIFT) | ((uint32_t)(128 - f->m) << Z_LARGE_M) | sgn;
}

static uint32_t z_encode_large(const zfmt *f, double a, uint32_t sgn)
{
    int e;
    (void)frexp(a, &e);
    int ex = (e - 1) - f->m;                   /* floor(log2 a) - m */
    if (ex > 127 - f->m) return z_inf(f, sgn);
    double v = ldexp(a, -(ex + f->m));         /* in [1,2) */
    uint32_t m = round_half_even(ldexp(v - 1.0, Z_LARGE_M));
    if (m == (1u << Z_LARGE_M)) { ex += 1; m = 0; }
    if (ex > 127 - f->m) return z_inf(f, sgn);
    return (2u << Z_MODE_SHIFT) | ((uint32_t)ex << Z_LARGE_M) | m | sgn;
}

uint32_t z_encode(const zfmt *f, double x)
{
    if (isnan(x)) return Z_NAN;
    uint32_t sgn = signbit(x) ? Z_SIGN : 0u;
    if (isinf(x)) return z_inf(f, sgn);
    double a = fabs(x);
    if (a == 0.0) return sgn;
    if (a >= ldexp(1.0, 128)) return z_inf(f, sgn);

    uint32_t code;
    if (a < 1.0) {
        int e;
        (void)frexp(a, &e);                    /* a = fr * 2^e, fr in [0.5,1) */
        e += Z_SMALL_BIAS - 1;                 /* e = floor(log2 a) + 127 */
        if (e <= 0) {
            uint32_t m = round_half_even(ldexp(a, Z_SMALL_BIAS + Z_SMALL_M - 1));
            code = (m >= (1u << Z_SMALL_M)) ? (1u << Z_SMALL_M) : m;
        } else {
            double v = ldexp(a, -(e - Z_SMALL_BIAS));   /* in [1,2) */
            uint32_t m = round_half_even(ldexp(v - 1.0, Z_SMALL_M));
            if (m == (1u << Z_SMALL_M)) { e += 1; m = 0; }
            /* e >= 127 means the value rounded up to 1.0, which is the first zone code */
            code = (e >= Z_SMALL_BIAS) ? (1u << Z_MODE_SHIFT)
                                       : (((uint32_t)e << Z_SMALL_M) | m);
        }
    } else if (a < ldexp(1.0, f->m)) {
        uint64_t steps = (((uint64_t)1 << f->m) - 1) << f->k;
        uint32_t p = round_half_even(ldexp(a - 1.0, f->k));
        code = ((uint64_t)p >= steps) ? z_encode_large(f, ldexp(1.0, f->m), sgn)
                                      : ((1u << Z_MODE_SHIFT) | p);
    } else {
        code = z_encode_large(f, a, sgn);
    }
    return code | sgn;
}

double z_decode(const zfmt *f, uint32_t code)
{
    uint32_t sgn = (code & Z_SIGN) ? 1u : 0u;
    uint32_t mode = (code >> Z_MODE_SHIFT) & 3u;
    uint32_t payload = code & Z_PAYLOAD_MASK;
    double v;

    switch (mode) {
    case 0: {
        uint32_t e = payload >> Z_SMALL_M;
        uint32_t m = payload & ((1u << Z_SMALL_M) - 1u);
        if (e >= Z_SMALL_BIAS) {
            v = 1.0 - ldexp(1.0, -(Z_SMALL_M + 1));
        } else if (e == 0) {
            v = ldexp((double)m, -(Z_SMALL_BIAS + Z_SMALL_M - 1));
        } else {
            v = ldexp((double)((1u << Z_SMALL_M) + m), (int)e - Z_SMALL_BIAS - Z_SMALL_M);
        }
        break;
    }
    case 1: {
        uint64_t steps = (((uint64_t)1 << f->m) - 1) << f->k;
        uint64_t p = payload;
        if (p >= steps) p = steps - 1;
        v = 1.0 + ldexp((double)p, -f->k);
        break;
    }
    case 2: {
        uint32_t e = payload >> Z_LARGE_M;
        uint32_t m = payload & ((1u << Z_LARGE_M) - 1u);
        if (e > (uint32_t)(127 - f->m)) return sgn ? -INFINITY : INFINITY;
        v = ldexp((double)((1u << Z_LARGE_M) + m), (int)e + f->m - Z_LARGE_M);
        break;
    }
    default:
        return NAN;
    }
    return sgn ? -v : v;
}

int z_is_canonical(const zfmt *f, uint32_t code)
{
    double v = z_decode(f, code);
    if (isnan(v)) return (code & 0x7FFFFFFFu) == Z_NAN;
    return z_encode(f, v) == code;
}
