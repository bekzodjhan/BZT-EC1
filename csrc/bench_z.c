/* Native arithmetic cost of the Z family, measured inside C.
 *
 * The ctypes bridge costs ~700 ns per call, which hides the arithmetic completely, so the Python
 * benchmark cannot rank the native encoders. This driver times the loops where the call overhead
 * is 1 in 1e6 instead of 1 in 1. Prints ns/op for a21h14 (af_encode) and every Z member, on the
 * same values.
 */
#include "bzt.h"

#include <math.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>

#define N 2000000
#define REPS 5

static double now_ns(void)
{
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return (double)ts.tv_sec * 1e9 + (double)ts.tv_nsec;
}

static int cmp_double(const void *a, const void *b)
{
    double x = *(const double *)a, y = *(const double *)b;
    return (x > y) - (x < y);
}

int main(void)
{
    double *vals = malloc(sizeof(double) * N);
    uint32_t *codes = malloc(sizeof(uint32_t) * N);
    double times[REPS];
    volatile double sink = 0;

    if (!vals || !codes) return 1;
    srand(12345);
    for (int i = 0; i < N; i++) {
        double e = (rand() % 8000) / 100.0 - 40.0;      /* 10^[-40, 40) */
        vals[i] = ((rand() % 2001) - 1000) / 1000.0 * pow(10.0, e);
    }

    printf("format,encode_ns,decode_ns\n");
    const zfmt *zs[4] = {&BZT_Z4, &BZT_Z16, &BZT_Z64, &BZT_Z128};

    /* a21h14 through the generic adaptive encoder */
    for (int r = 0; r < REPS; r++) {
        double t0 = now_ns();
        for (int i = 0; i < N; i++) codes[i] = af_encode(&BZT_A21, vals[i]);
        times[r] = (now_ns() - t0) / N;
    }
    qsort(times, REPS, sizeof(double), cmp_double);
    double enc = times[REPS / 2];
    for (int r = 0; r < REPS; r++) {
        double t0 = now_ns();
        for (int i = 0; i < N; i++) sink += af_decode(&BZT_A21, codes[i]);
        times[r] = (now_ns() - t0) / N;
    }
    qsort(times, REPS, sizeof(double), cmp_double);
    printf("a21h14,%.2f,%.2f\n", enc, times[REPS / 2]);

    for (int k = 0; k < 4; k++) {
        for (int r = 0; r < REPS; r++) {
            double t0 = now_ns();
            for (int i = 0; i < N; i++) codes[i] = z_encode(zs[k], vals[i]);
            times[r] = (now_ns() - t0) / N;
        }
        qsort(times, REPS, sizeof(double), cmp_double);
        enc = times[REPS / 2];
        for (int r = 0; r < REPS; r++) {
            double t0 = now_ns();
            for (int i = 0; i < N; i++) sink += z_decode(zs[k], codes[i]);
            times[r] = (now_ns() - t0) / N;
        }
        qsort(times, REPS, sizeof(double), cmp_double);
        printf("%s,%.2f,%.2f\n", zs[k]->name, enc, times[REPS / 2]);
    }
    free(vals);
    free(codes);
    return sink == 1e300 ? 2 : 0;      /* the sink keeps the compiler from eliding the loops */
}
