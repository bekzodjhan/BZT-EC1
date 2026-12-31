#define _POSIX_C_SOURCE 199309L
/* Timing for the C arithmetic: encode, decode, the four scalar ops, exact dot, per-step dot, and the
 * float32 / float64 dot over the same vector so the cost of exact accumulation is visible.
 *
 * Usage: ./bench_zarith [n]   (default 65536 elements, five repeats, best time reported)
 * Output: op,format,n,ns_per_op
 */
#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#include "zarith.h"

static double now_ns(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1e9 + (double)ts.tv_nsec;
}

static uint64_t rng_state = 0x9E3779B97F4A7C15ull;

static uint64_t xorshift(void) {
    rng_state ^= rng_state << 13;
    rng_state ^= rng_state >> 7;
    rng_state ^= rng_state << 17;
    return rng_state;
}

static double rand_double(double lo, double hi) {
    return lo + (hi - lo) * ((double)(xorshift() >> 11) / 9007199254740992.0);
}

#define REPEATS 5

static double best(int n, double (*fn)(void *), void *ctx) {
    double t = 1e30;
    for (int r = 0; r < REPEATS; r++) {
        double t0 = now_ns();
        fn(ctx);
        double dt = now_ns() - t0;
        if (dt < t) t = dt;
    }
    return t / (double)n;
}

typedef struct {
    const zfmt *f;
    double *vals;
    uint32_t *codes;
    uint32_t *other;
    volatile uint64_t sink;
} ctx_t;

static double run_encode(void *p) {
    ctx_t *c = p;
    uint64_t s = 0;
    for (int i = 0; i < 65536; i++) s += z_encode(c->f, c->vals[i]);
    c->sink = s;
    return 0;
}

static double run_decode(void *p) {
    ctx_t *c = p;
    double s = 0;
    for (int i = 0; i < 65536; i++) s += z_decode(c->f, c->codes[i]);
    c->sink = (uint64_t)s;
    return 0;
}

static double run_add(void *p) {
    ctx_t *c = p;
    uint32_t acc = 0;
    for (int i = 0; i < 65536; i++) acc = z_add(c->f, acc, c->codes[i]);
    c->sink = acc;
    return 0;
}

static double run_mul(void *p) {
    ctx_t *c = p;
    uint32_t acc = 0;
    for (int i = 0; i < 65536; i++) acc = z_mul(c->f, acc, c->codes[i]);
    c->sink = acc;
    return 0;
}

static double run_div(void *p) {
    ctx_t *c = p;
    uint32_t acc = 0;
    for (int i = 0; i < 65536; i++) acc = z_div(c->f, c->codes[i], c->other[i]);
    c->sink = acc;
    return 0;
}

static double run_dot(void *p) {
    ctx_t *c = p;
    c->sink = z_dot(c->f, c->codes, c->other, 65536);
    return 0;
}

static double run_dot_naive(void *p) {
    ctx_t *c = p;
    c->sink = z_dot_naive(c->f, c->codes, c->other, 65536);
    return 0;
}

static float *g_f32a, *g_f32b;
static double *g_f64a, *g_f64b;

static double run_dot_f32(void *p) {
    (void)p;
    float acc = 0.0f;
    for (int i = 0; i < 65536; i++) acc += g_f32a[i] * g_f32b[i];
    ctx_t dummy = {0};
    (void)dummy;
    return (double)acc;
}

static double run_dot_f64(void *p) {
    (void)p;
    double acc = 0.0;
    for (int i = 0; i < 65536; i++) acc += g_f64a[i] * g_f64b[i];
    return acc;
}

int main(int argc, char **argv) {
    int n = argc > 1 ? atoi(argv[1]) : 65536;
    if (n <= 0 || n > 65536) n = 65536;
    const zfmt *members[4] = {&BZT_Z4, &BZT_Z16, &BZT_Z64, &BZT_Z128};
    double *vals = malloc(sizeof(double) * 65536);
    uint32_t *codes = malloc(sizeof(uint32_t) * 65536);
    uint32_t *other = malloc(sizeof(uint32_t) * 65536);
    g_f32a = malloc(sizeof(float) * 65536);
    g_f32b = malloc(sizeof(float) * 65536);
    g_f64a = malloc(sizeof(double) * 65536);
    g_f64b = malloc(sizeof(double) * 65536);
    for (int i = 0; i < 65536; i++) {
        vals[i] = rand_double(-64.0, 64.0);
        g_f64a[i] = vals[i];
        g_f64b[i] = rand_double(-4.0, 4.0);
        g_f32a[i] = (float)g_f64a[i];
        g_f32b[i] = (float)g_f64b[i];
    }
    printf("op,format,n,ns_per_op\n");
    for (int m = 0; m < 4; m++) {
        ctx_t c = {.f = members[m], .vals = vals, .codes = codes, .other = other, .sink = 0};
        for (int i = 0; i < 65536; i++) {
            codes[i] = z_encode(members[m], vals[i]);
            other[i] = z_encode(members[m], g_f64b[i]);
        }
        printf("encode,%s,%d,%.2f\n", members[m]->name, n, best(n, run_encode, &c));
        printf("decode,%s,%d,%.2f\n", members[m]->name, n, best(n, run_decode, &c));
        printf("add,%s,%d,%.2f\n", members[m]->name, n, best(n, run_add, &c));
        printf("mul,%s,%d,%.2f\n", members[m]->name, n, best(n, run_mul, &c));
        printf("div,%s,%d,%.2f\n", members[m]->name, n, best(n, run_div, &c));
        printf("dot_exact,%s,%d,%.2f\n", members[m]->name, n, best(n, run_dot, &c));
        printf("dot_perstep,%s,%d,%.2f\n", members[m]->name, n, best(n, run_dot_naive, &c));
    }
    printf("dot_exact,float32,%d,%.2f\n", n, best(n, run_dot_f32, NULL));
    printf("dot_exact,float64,%d,%.2f\n", n, best(n, run_dot_f64, NULL));
    free(vals); free(codes); free(other);
    free(g_f32a); free(g_f32b); free(g_f64a); free(g_f64b);
    return 0;
}
