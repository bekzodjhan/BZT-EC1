# Results summary

Source: `results/accuracy.csv`, `results/speed.csv`, `results/quant.csv`,
`results/compression.csv`, `results/pareto.csv`, `results/native_bench.csv`. Environment in
`results/environment.txt`; one record per suite in `experiments/records/`.

Reference is exact (`Fraction`); floats appear only in this summary.

## 1. Accuracy: where the format wins

Max absolute error, same 32 bits, same values:

| dataset | p24 | **a21h14** | q1616 | posit32 |
|---|---|---|---|---|
| `synthetic_uniform_pm128` | 3.81e-06 | **1.19e-07 (32x)** | 7.63e-06 | 4.76e-07 |
| `near_integer` | 3.81e-06 | **1.48e-08 (257x)** | 7.62e-06 | 4.74e-07 |
| `market_cents` | 3.80e-06 | **1.19e-07 (32x)** | 7.62e-06 | 4.73e-07 |
| `domain_telemetry` | 9.53e-07 | **1.19e-07 (8x)** | 7.62e-06 | 1.19e-07 (tie) |
| `adversarial` (midpoints) | 3.70e-06 | **1.19e-07 (31x)** | 7.51e-06 | 3.58e-07 |

Median absolute error on `near_integer`: **2.74e-09 vs 9.92e-07** (362x).

## 2. Accuracy: where it loses

| dataset | p24 max rel | **a21h14** max rel | verdict |
|---|---|---|---|
| `synthetic_uniform_pm1` | 5.48e-08 | 2.00e-07 | **3.7x worse** |
| `synthetic_normal` | 5.64e-08 | 2.05e-07 | 3.6x worse |
| `synthetic_log_normal` | 5.54e-08 | 2.22e-07 | 4.0x worse |
| `domain_activations` | 5.33e-08 | 2.25e-07 | 4.2x worse |

Relative error is binary32's home ground: 24 significand bits against 21. Outside the zone the
format is simply a worse float, and the tables say so.

## 3. The promise test

An absolute bound of `2^-20` on `[-128,128]`, counted as violations out of 400 values:

| format | violations | max ULP |
|---|---|---|
| **a21h14** | **0** | 0.50 |
| posit32 | 0 | 0.50 |
| p24 | 197 | 0.50 |
| q1616 | 354 | 0.50 |

Every format is correctly rounded (`max_ulp = 0.50`), but only the two with an absolute zone keep
the absolute promise.

## 4. Speed

| path | encode | decode | note |
|---|---|---|---|
| C (`csrc/bench_v14`, -O3) | **38.6 ns** | **4.9 ns** | the real cost |
| C via ctypes | 642 ns | 662 ns | includes ~600 ns call overhead |
| Python reference | 156,520 ns | 5,704 ns | exact rational candidates |
| binary32 Python (`p24`) | 7,674 ns | 3,703 ns | oracle, also exact |
| Q16.16 Python | **1,741 ns** | **655 ns** | cheapest here |
| posit32 Python | 13,112 ns | 8,405 ns | regime encoding |

A hardware `float` cast is 0.95 ns, so the native encoder is **40x** a cast, not 4x and not 400x.

## 5. Compression (bits per value, lossless unless stated)

| series | p24 raw | p24 + zlib | a21h raw | a21h + zlib | Gorilla (both) | bfp8 (lossy) |
|---|---|---|---|---|---|---|
| `domain_telemetry` | 32.0 | **25.69** | 32.0 | 28.56 | 33.0 | 9.5 (err 3.1e-2) |
| `market_cents` | 32.0 | **29.38** | 32.0 | 32.22 | 33.0 | 9.5 (err 1.25e-1) |

Binary32 codes compress better than A21H codes: the class field breaks byte alignment. This is a
cost of the design, measured, not hidden.

## 6. Against ML quantizers (bits vs error)

| method | bits | max abs (`market_cents`) | max rel |
|---|---|---|---|
| A21H | 32 | 1.19e-07 | 3.77e-08 |
| fp16 | 16 | 3.11e-02 | 4.44e-04 |
| bf16 | 16 | 2.49e-01 | 3.72e-03 |
| int8 | 8 | 5.01e-01 | 2.59e-01 |
| fp8 e4m3 | 8 | 3.98e+00 | 5.85e-02 |
| int4 | 4 | 9.12e+00 | 1.00e+00 |
| fp4 e2m1 | 4 | 1.22e+02 | 9.53e-01 |

At equal storage A21H wins by orders of magnitude; per bit it does not. Both statements are in
`docs/CLAIMS_LEDGER.md` (C12 accepted, C13 rejected).

## 7. Pareto front (max relative error vs encode time, per dataset)

On every synthetic dataset the front is the same three points: **posit32** (best relative error,
12.7 us), **p24** (middle, 7.5 us), **a21h14** (fastest at 633 ns through ctypes, worst relative
error of the three). Q16.16 is excluded from the front on these datasets because its relative
error is 10^2-10^3 times worse.

Reading the front: if you need relative precision, A21H is not on the frontier. If you need
*absolute* precision inside the zone, it is the only point that keeps the promise (C5).

## 8. Price ledger (end-to-end)

10,000 trades, quantity 1..7, prices from `market_cents`:

| format | notional error | relative |
|---|---|---|
| **a21h14** | **6.996e-05** | 2.74e-11 |
| p24 | 6.172e-04 | 2.42e-10 |
| q1616 | 4.193e-04 | 1.64e-10 |

8.8x closer to the exact total than binary32, because every price is inside the zone.

## 9. What the numbers do not support

* "A21H is better than binary32": false in general, true only inside the zone for absolute error.
* "BZT is better for AI": false at equal bits (C13, C14).
* "BZT compresses better": false with generic codecs (C10, C11).
* "BZT is fast": only in C (38.6 ns), never in the Python reference (156 us).
* "BZT is novel": unverified (C16).
