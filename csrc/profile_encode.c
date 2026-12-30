/* Where the encoder's time goes: in-zone (ring + body) against out-of-zone (body only).

    make -C csrc profile && ./csrc/profile_encode

`results/native_bench.csv` reports one number per operation, which invites guesses about the
cause. This splits the same encoder by input region, so a change can be attributed instead of
assumed. The 2026-12-31 run that motivated it:

    hybrid in-zone     42.2 ns     hull only      8.3 ns
    hybrid out-of-zone 12.5 ns     wide range    12.6 ns

i.e. the in-zone path costs 30 ns more than the body-only path, and the +-2 -> +-1 window cut
did not move it: the window is not the cost, the two candidate evaluations are.
*/
#define _POSIX_C_SOURCE 200809L
#include "bzt.h"
#include "bzt_fast.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#define N (1 << 20)
#define REPS 7

static double xs[N];
static volatile uint32_t sink;

static double now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1e9 + (double)ts.tv_nsec;
}

static void bench(const char *tag, uint32_t (*fn)(const afmt *, double))
{
    double best = 1e18;
    for (int r = 0; r < REPS; r++) {
        double t0 = now_ns();
        uint32_t acc = 0;
        for (int i = 0; i < N; i++) acc += fn(&BZT_A21H, xs[i]);
        double dt = now_ns() - t0;
        sink = acc;
        if (dt < best) best = dt;
    }
    printf("%-22s %7.2f ns/encode\n", tag, best / N);
}

int main(void)
{
    srand(12345);
    for (int i = 0; i < N; i++) xs[i] = 1.0 + (double)rand() / RAND_MAX * 126.0;
    bench("hybrid in-zone", bf_encode_hybrid);
    bench("hull only, in-zone", bf_encode);
    for (int i = 0; i < N; i++) xs[i] = 1e3 + (double)rand() / RAND_MAX * 1e6;
    bench("hybrid out-of-zone", bf_encode_hybrid);
    for (int i = 0; i < N; i++) xs[i] = 1e-3 + (double)rand() / RAND_MAX * 1e30;
    bench("hybrid wide range", bf_encode_hybrid);
    for (int i = 0; i < N; i++) xs[i] = (double)(1 + rand() % 127);
    bench("integers in-zone", bf_encode_hybrid);
    for (int i = 0; i < N; i++)
        xs[i] = (double)(1 + rand() % 127) + (double)(rand() % 101) / 100.0;
    bench("cents in-zone", bf_encode_hybrid);
    return 0;
}
