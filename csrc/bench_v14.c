#define _POSIX_C_SOURCE 200809L
/* v1 speed harness: encode, decode and the four arithmetic operations, per format.

    make -C csrc && csrc/build/bench_v1 --csv > results/ce32_v1/speed.csv

One binary, one -O2 build, the same arrays for every format. `float32` is the hardware
baseline; `q16.16` is integer fixed point; `a21h` is the headline format (N=7) and `a21h_n9`
the N=9 alternative. In-format arithmetic is measured the honest way: decode both operands,
apply the operation in binary64, then encode the result again — that is what "arithmetic in a
software format" costs. Exact accumulation (`acc46`) is timed separately for the two ring
formats whose values sit on the 2^-23 grid.
*/
#include "bzt.h"
#include "bzt_fast.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define N (1 << 20)
#define REPS 7

static const afmt A21H_N9 = {"a21h14_n9", 10, 19, 9, 20, 0, 5, 511, 1023};

typedef struct {
    const char *name;
    uint32_t (*enc)(double);
    double (*dec)(uint32_t);
} vfmt;

static uint32_t e_f32(double x) { float f = (float)x; uint32_t c; memcpy(&c, &f, 4); return c; }
static double d_f32(uint32_t c) { float f; memcpy(&f, &c, 4); return (double)f; }
static uint32_t e_a21h(double x) { return bf_encode_hybrid(&BZT_A21H, x); }
static double d_a21h(uint32_t c) { return bf_decode_hybrid(&BZT_A21H, c); }
static uint32_t e_n9(double x) { return bf_encode_hybrid(&A21H_N9, x); }
static double d_n9(uint32_t c) { return bf_decode_hybrid(&A21H_N9, c); }
static uint32_t e_v14(double x) { return bf_encode_v14(&BZT_A21H, x); }
static double d_v14(uint32_t c) { return bf_decode_v14(&BZT_A21H, c); }
static uint32_t e_v14n9(double x) { return bf_encode_v14(&A21H_N9, x); }
static double d_v14n9(uint32_t c) { return bf_decode_v14(&A21H_N9, c); }
static uint32_t e_a21(double x) { return bf_encode(&BZT_A21, x); }
static double d_a21(uint32_t c) { return bf_decode(&BZT_A21, c); }
static uint32_t e_fix(double x) { return bf_encode(&BZT_A21_FIX, x); }
static double d_fix(uint32_t c) { return bf_decode(&BZT_A21_FIX, c); }
static uint32_t e_posit(double x) { return posit32_encode(x); }
static double d_posit(uint32_t c) { return posit32_decode(c); }

static uint32_t e_q16(double x)
{
    double s = x * 65536.0;
    long long q = llround(s);
    if (q > 2147483647LL) q = 2147483647LL;
    if (q < -2147483648LL) q = -2147483648LL;
    return (uint32_t)(int32_t)q;
}
static double d_q16(uint32_t c) { return (double)(int32_t)c / 65536.0; }

static const vfmt FMTS[] = {
    {"float32", e_f32, d_f32},
    {"a21h", e_a21h, d_a21h},
    {"a21h_n9", e_n9, d_n9},
    {"a21h14", e_v14, d_v14},
    {"a21h14_n9", e_v14n9, d_v14n9},
    {"a21", e_a21, d_a21},
    {"a21_fix", e_fix, d_fix},
    {"posit32_es2", e_posit, d_posit},
    {"q16.16", e_q16, d_q16},
};
#define NFMT ((int)(sizeof FMTS / sizeof FMTS[0]))

static double xa[N], xb[N];
static uint32_t ca[N], cb[N];

static double now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1e9 + (double)ts.tv_nsec;
}

static int cmpd(const void *p, const void *q)
{
    double a = *(const double *)p, b = *(const double *)q;
    return (a > b) - (a < b);
}

static uint64_t rng_state = 0x243F6A8885A308D3ull;
static double urand(void)
{
    rng_state ^= rng_state << 13;
    rng_state ^= rng_state >> 7;
    rng_state ^= rng_state << 17;
    return (double)(rng_state >> 11) / 9007199254740992.0;
}

/* ---------------------------------------------------------------- kernels */
/* One macro per format so every kernel calls its encoder/decoder directly: an indirect call
 * per value would add ~2 ns to every row and flatten the differences that matter. */

#define GEN_OPS(TAG, ENC, DEC)                                                              \
    static double TAG##_enc(long n)                                                         \
    {                                                                                       \
        double s = 0;                                                                        \
        for (long i = 0; i < n; i++) s += (double)ENC(xa[i]);                                \
        return s;                                                                            \
    }                                                                                        \
    static double TAG##_dec(long n)                                                          \
    {                                                                                        \
        double s = 0;                                                                        \
        for (long i = 0; i < n; i++) s += DEC(ca[i]);                                        \
        return s;                                                                            \
    }                                                                                        \
    static double TAG##_add(long n)                                                          \
    {                                                                                        \
        double s = 0;                                                                        \
        for (long i = 0; i < n; i++) s += DEC(ENC(DEC(ca[i]) + DEC(cb[i])));                  \
        return s;                                                                            \
    }                                                                                        \
    static double TAG##_sub(long n)                                                          \
    {                                                                                        \
        double s = 0;                                                                        \
        for (long i = 0; i < n; i++) s += DEC(ENC(DEC(ca[i]) - DEC(cb[i])));                  \
        return s;                                                                            \
    }                                                                                        \
    static double TAG##_mul(long n)                                                          \
    {                                                                                        \
        double s = 0;                                                                        \
        for (long i = 0; i < n; i++) s += DEC(ENC(DEC(ca[i]) * DEC(cb[i])));                  \
        return s;                                                                            \
    }                                                                                        \
    static double TAG##_div(long n)                                                          \
    {                                                                                        \
        double s = 0;                                                                        \
        for (long i = 0; i < n; i++) {                                                       \
            double d = DEC(cb[i]);                                                           \
            s += DEC(ENC(d == 0.0 ? 0.0 : DEC(ca[i]) / d));                                   \
        }                                                                                    \
        return s;                                                                            \
    }                                                                                        \
    static double TAG##_dot(long n)                                                          \
    {                                                                                        \
        double s = 0;                                                                        \
        for (long i = 0; i < n; i++) s = DEC(ENC(s + DEC(ca[i]) * DEC(cb[i])));               \
        return s;                                                                            \
    }                                                                                        \
    static double TAG##_acc(long n)                                                          \
    {                                                                                        \
        double s = 0;                                                                        \
        for (long i = 0; i < n; i++) s = DEC(ENC(s + DEC(ca[i])));                            \
        return s;                                                                            \
    }

GEN_OPS(f32, e_f32, d_f32)
GEN_OPS(v14, e_v14, d_v14)
GEN_OPS(v14n9, e_v14n9, d_v14n9)
GEN_OPS(a21h, e_a21h, d_a21h)
GEN_OPS(n9, e_n9, d_n9)
GEN_OPS(a21, e_a21, d_a21)
GEN_OPS(fix, e_fix, d_fix)
GEN_OPS(posit, e_posit, d_posit)
GEN_OPS(q16, e_q16, d_q16)

static const char *OP_NAMES[8] = {"encode", "decode", "add", "sub", "mul", "div", "dot",
                                  "accumulate"};

typedef struct {
    const char *name;
    double (*fn[8])(long);
} row;

static const row TABLE[] = {
    {"float32", {f32_enc, f32_dec, f32_add, f32_sub, f32_mul, f32_div, f32_dot, f32_acc}},
    {"a21h14",
     {v14_enc, v14_dec, v14_add, v14_sub, v14_mul, v14_div, v14_dot, v14_acc}},
    {"a21h14_n9",
     {v14n9_enc, v14n9_dec, v14n9_add, v14n9_sub, v14n9_mul, v14n9_div, v14n9_dot,
      v14n9_acc}},
    {"a21h", {a21h_enc, a21h_dec, a21h_add, a21h_sub, a21h_mul, a21h_div, a21h_dot, a21h_acc}},
    {"a21h_n9", {n9_enc, n9_dec, n9_add, n9_sub, n9_mul, n9_div, n9_dot, n9_acc}},
    {"a21", {a21_enc, a21_dec, a21_add, a21_sub, a21_mul, a21_div, a21_dot, a21_acc}},
    {"a21_fix", {fix_enc, fix_dec, fix_add, fix_sub, fix_mul, fix_div, fix_dot, fix_acc}},
    {"posit32_es2",
     {posit_enc, posit_dec, posit_add, posit_sub, posit_mul, posit_div, posit_dot, posit_acc}},
    {"q16.16", {q16_enc, q16_dec, q16_add, q16_sub, q16_mul, q16_div, q16_dot, q16_acc}},
};
#define NROW ((int)(sizeof TABLE / sizeof TABLE[0]))

/* exact accumulation of the *stored* values (A21 ring codes live on the 2^-23 grid) */
static double k_dot_exact_fix(long n)
{
    acc46 a;
    acc46_init(&a);
    for (long i = 0; i < n; i++) acc46_add_product(&a, ca[i], cb[i]);
    return acc46_result(&a);
}

static double k_dot_exact_f32(long n)
{
    acc_t a;
    acc_init(&a);
    for (long i = 0; i < n; i++) {
        float x, y;
        memcpy(&x, &ca[i], 4);
        memcpy(&y, &cb[i], 4);
        acc_add_product_f32(&a, x, y);
    }
    return acc_result(&a);
}

/* ---------------------------------------------------------------- driver */

static double timeit(double (*fn)(long), long n)
{
    double t[REPS];
    volatile double sink = fn(n);
    for (int r = 0; r < REPS; r++) {
        double t0 = now_ns();
        sink = fn(n);
        double t1 = now_ns();
        t[r] = (t1 - t0) / (double)n;
    }
    (void)sink;
    qsort(t, REPS, sizeof t[0], cmpd);
    return t[REPS / 2];
}

int main(int argc, char **argv)
{
    int csv = argc > 1 && !strcmp(argv[1], "--csv");
    long n = N;

    /* market-shaped data: prices near integers inside the zone, and quantities near 1 */
    for (long i = 0; i < n; i++) {
        xa[i] = (double)(1 + (long)(urand() * 127.0)) + (double)(long)(urand() * 100.0) / 100.0;
        xb[i] = (urand() * 2.0 - 1.0) * 0.5;
    }
    for (int k = 0; k < NROW; k++) {
        const row *r = &TABLE[k];
        const vfmt *f = &FMTS[k];
        for (long i = 0; i < n; i++) {
            ca[i] = f->enc(xa[i]);
            cb[i] = f->enc(xb[i]);
        }
        for (int o = 0; o < 8; o++) {
            double ns = timeit(r->fn[o], n);
            if (csv) printf("%s,%s,%.3f\n", r->name, OP_NAMES[o], ns);
            else printf("%-12s %-11s %8.3f ns\n", r->name, OP_NAMES[o], ns);
        }
    }

    /* exact dot on the 2^-23 grid: A21-fix codes and hardware float32 codes */
    double t_fix, t_f32;
    for (long i = 0; i < n; i++) {
        ca[i] = e_fix(xa[i]);
        cb[i] = e_fix(xb[i]);
    }
    t_fix = timeit(k_dot_exact_fix, n);
    for (long i = 0; i < n; i++) {
        ca[i] = e_f32(xa[i]);
        cb[i] = e_f32(xb[i]);
    }
    t_f32 = timeit(k_dot_exact_f32, n);
    if (csv) {
        printf("a21_fix,dot_exact_acc46,%.3f\n", t_fix);
        printf("float32,dot_exact_kulisch,%.3f\n", t_f32);
    } else {
        printf("%-12s %-11s %8.3f ns\n", "a21_fix", "dot_exact", t_fix);
        printf("%-12s %-11s %8.3f ns\n", "float32", "dot_exact", t_f32);
    }
    return 0;
}
