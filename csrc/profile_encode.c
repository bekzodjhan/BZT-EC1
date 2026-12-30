/* Where the encoder's time goes. Two jobs, one harness:

    make -C csrc profile && ./csrc/profile_encode                 # best of 7, for a quick look
    ./csrc/profile_encode --reps 30 --raw results/native_raw.csv   # the protocol of §6: every
                                                                   # repetition, kept as raw data

`results/native_bench.csv` reports one number per operation, which invites guesses about the
cause. This splits the same encoder by input region, so a change can be attributed instead of
assumed. The 2026-12-31 run that motivated it:

    hybrid in-zone     42.2 ns     hull only      8.3 ns
    hybrid out-of-zone 12.5 ns     wide range    12.6 ns

i.e. the in-zone path costs 30 ns more than the body-only path, and the +-2 -> +-1 window cut
did not move it: the window is not the cost, the two candidate evaluations are.

A single repetition is not a measurement: `--reps` keeps every sample and reports the median and
the interquartile range, which is what `docs/BENCHMARKS.md` asks for. The raw CSV is the evidence;
nothing here selects the best sample and calls it the result.
*/
#define _POSIX_C_SOURCE 200809L
#include "bzt.h"
#include "bzt_fast.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>

#define N (1 << 20)

static double xs[N];
static volatile uint32_t sink;

static double now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1e9 + (double)ts.tv_nsec;
}

static int cmp_d(const void *p, const void *q)
{
    double a = *(const double *)p, b = *(const double *)q;
    return (a > b) - (a < b);
}

static double quantile(const double *sorted, int n, double q)
{
    double pos = q * (double)(n - 1);
    int lo = (int)floor(pos), hi = (int)ceil(pos);
    if (hi >= n) hi = n - 1;
    return sorted[lo] + (pos - (double)lo) * (sorted[hi] - sorted[lo]);
}

static void bench(const char *tag, uint32_t (*fn)(const afmt *, double), int reps, FILE *raw,
                  double *out_median, double *out_iqr)
{
    double *samples = malloc((size_t)reps * sizeof *samples);
    if (!samples) abort();
    for (int r = 0; r < reps; r++) {
        double t0 = now_ns();
        uint32_t acc = 0;
        for (int i = 0; i < N; i++) acc += fn(&BZT_A21H, xs[i]);
        double dt = now_ns() - t0;
        sink = acc;
        samples[r] = dt / N;
        if (raw) fprintf(raw, "%s,%d,%.4f\n", tag, r, samples[r]);
    }
    qsort(samples, (size_t)reps, sizeof *samples, cmp_d);
    double med = quantile(samples, reps, 0.5);
    double lo = quantile(samples, reps, 0.25), hi = quantile(samples, reps, 0.75);
    *out_median = med;
    *out_iqr = hi - lo;
    printf("%-22s median %7.2f  IQR %6.2f  min %7.2f  max %7.2f  (%d reps)\n",
           tag, med, hi - lo, samples[0], samples[reps - 1], reps);
    free(samples);
}

int main(int argc, char **argv)
{
    int reps = 7;
    const char *raw_path = NULL;
    for (int i = 1; i < argc; i++) {
        if (strcmp(argv[i], "--reps") == 0 && i + 1 < argc) reps = atoi(argv[++i]);
        else if (strcmp(argv[i], "--raw") == 0 && i + 1 < argc) raw_path = argv[++i];
        else { fprintf(stderr, "usage: %s [--reps N] [--raw FILE]\n", argv[0]); return 2; }
    }
    if (reps < 1) reps = 1;

    FILE *raw = NULL;
    if (raw_path) {
        raw = fopen(raw_path, "w");
        if (!raw) { perror(raw_path); return 1; }
        fprintf(raw, "path,rep,ns_per_encode\n");
    }

    double med, iqr;
    srand(12345);
    for (int i = 0; i < N; i++) xs[i] = 1.0 + (double)rand() / RAND_MAX * 126.0;
    bench("hybrid in-zone", bf_encode_hybrid, reps, raw, &med, &iqr);
    bench("hull-only in-zone", bf_encode, reps, raw, &med, &iqr);
    for (int i = 0; i < N; i++) xs[i] = 1e3 + (double)rand() / RAND_MAX * 1e6;
    bench("hybrid out-of-zone", bf_encode_hybrid, reps, raw, &med, &iqr);
    for (int i = 0; i < N; i++) xs[i] = 1e-3 + (double)rand() / RAND_MAX * 1e30;
    bench("hybrid wide range", bf_encode_hybrid, reps, raw, &med, &iqr);
    for (int i = 0; i < N; i++) xs[i] = (double)(1 + rand() % 127);
    bench("integers in-zone", bf_encode_hybrid, reps, raw, &med, &iqr);
    for (int i = 0; i < N; i++)
        xs[i] = (double)(1 + rand() % 127) + (double)(rand() % 101) / 100.0;
    bench("cents in-zone", bf_encode_hybrid, reps, raw, &med, &iqr);
    if (raw) fclose(raw);
    return 0;
}
