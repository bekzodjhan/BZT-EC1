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

## 5a. Against ZFP 1.0.1 (a real state-of-the-art compressor)

`zfpy 1.0.1`, fixed-accuracy mode at the same absolute bound (`2^-20`) that the format promises,
and fixed-rate 16 for the equal-bits axis. `results/compression.csv`, codec `zfp`.

**At equal error (`2^-20` absolute):**

| series | A21H + zlib | A21H field-split | p24 + zlib | ZFP @ `2^-20` | ZFP measured error |
|---|---|---|---|---|---|
| `market_cents` | 32.22 | 31.24 | **29.38** | 33.12 | 4.5e-07 |
| `near_integer` | 30.92 | 29.92 | **25.60** | 33.12 | 4.3e-07 |
| `domain_telemetry` | 28.56 | **23.93** | 25.69 | 27.20 | 4.9e-07 |
| `domain_simulation` | **20.57** | 25.56 | 16.22 | 29.11 | 3.8e-07 |
| `domain_activations` | **17.76** | 19.29 | 18.48 | 23.25 | 4.4e-07 |
| `synthetic_heavy_tail` | 31.04 | 29.26 | 30.38 | **28.48** | 5.5e-07 |

A21H + zlib needs fewer bits than ZFP on **four of six** series (and `domain_simulation` by a wide
margin, 20.57 vs 29.11). ZFP wins on `domain_telemetry` and `synthetic_heavy_tail`. Binary32 + zlib
wins on the two price series.

**At equal bits (16):** ZFP fixed-rate 16 gives max abs errors of 6.6e-02 (`market_cents`), 3.0e-03
(`near_integer`), 9.1e-03 (telemetry), 2.0e-02 (simulation), 4.9e-04 (activations). fp16 at the same
16 bits gives 3.1e-02 and 7.8e-03 on the first and third, so fp16 is roughly 2x better than ZFP at
equal rate on this data — ZFP's advantage is array structure, not scalar precision.

**What this changes.** The earlier claim "A21H codes compress worse" (C10) is true at *equal raw
bits* and misleading at *equal error bound*: against the state of the art at the bound the format
promises, A21H + a generic codec is competitive on 4 of 6 series. Both rows are kept.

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

## 9. Exhaustive verification (all 2^32 codes)

`results/exhaustive.csv`, produced by `csrc/exhaustive` over four shards:

| format | codes | canonical (stride 1009) | non-canonical | unreachable ring codes | value lost |
|---|---|---|---|---|---|
| `a21h14` | 4,294,967,296 | 2,868,006 | 203,938 | 16,777,216 | **0** |
| `a21h14_n9` | 4,294,967,296 | 2,906,636 | 200,644 | 4,194,304 | **0** |
| `a21h` | 4,294,967,296 | 2,868,006 | 203,938 | 16,777,214 | **0** |
| `a21h_n9` | 4,294,967,296 | 2,906,636 | 200,644 | 4,194,302 | **0** |
| `a21` | 4,294,967,296 | 2,016,092 | 0 | 8,388,608 | **0** |
| `a21_fix` | 4,294,967,296 | 2,086,760 | 0 | 8,388,608 | **0** |

Every code decodes; no value is lost when a duplicate code is re-encoded. The 16.8 M unreachable
ring codes are the measured size of F-EC1-01 (0.39 % of the space).

## 10. Zone-width ablation (does `N = 7` earn its place?)

`results/zone_width.csv`, `N = 5..9`, `F = 29 - N`, all 13 datasets:

| N | F | median in-zone abs | worst out-of-zone rel | `2^-20` violations | in-zone share |
|---|---|---|---|---|---|
| 5 | 24 | **1.32e-08** | 1.31e-07 | 1186 | 0.38 |
| 6 | 23 | 2.91e-08 | 1.31e-07 | 780 | 0.47 |
| **7** | 22 | 5.90e-08 | 1.31e-07 | **4** | 0.64 |
| 8 | 21 | 1.18e-07 | 1.31e-07 | 4 | 0.64 |
| 9 | 20 | 1.60e-07 | 1.31e-07 | 4 | 0.64 |

Two findings, one of them against the design's own intuition:

1. A wider zone does **not** buy absolute precision — it costs it. Inside the zone the step is
   `2^-F`, and `F = 29 - N`, so `N = 5` is 4.5x more precise in-zone than `N = 7`.
2. But `N = 5` and `N = 6` break the `2^-20` promise 1186 and 780 times on these datasets, because
   values above 32 and 64 fall outside their zones. `N = 7` is the **smallest** width that keeps
   the promise for magnitudes below 128, and among the widths that keep it, it is the most precise
   in-zone. `N = 8` and `N = 9` are dominated: same promise, 2-2.7x worse precision.

The design rule that follows is not "wide zone is better" but **"the smallest zone that covers the
workload's magnitudes"**, which is what `docs/FORMAT_SPEC.md` should say and now does.

## 11. Field-split compression (O5, rejected)

| series | p24 + zlib | a21h14 + zlib | p24 split | a21h14 split | winner |
|---|---|---|---|---|---|
| `market_cents` | 29.38 | 32.22 | **26.48** | 31.24 | p24 by 18 % |
| `domain_telemetry` | 25.69 | 28.56 | **23.51** | 23.93 | p24 by 1.8 % |
| `near_integer` | 25.60 | 30.92 | **24.34** | 29.92 | p24 by 23 % |
| `domain_activations` | 18.48 | 17.76 | 19.96 | **19.29** | **a21h14 by 3.4 %** |

Splitting the word into class/exponent/payload streams and compressing each recovers most of A21H's
deficit on telemetry (28.56 → 23.93) but binary32 gains too, so the deficit is intrinsic to the
representation, not an alignment artefact. One series favours A21H.

## 11a. 3-D fields at scale (110,592 values, `48^3`)

`results/fields.csv`, same absolute error bound `2^-20`:

| field | A21H+split (bits/value, max abs) | p24+split (bits/value) | ZFP @ `2^-20` (bits, max abs) |
|---|---|---|---|
| `smooth` | **11.43**, 1.19e-07 | 12.07 | 24.20, 5.30e-07 |
| `gradient` | **15.38**, 1.19e-07 | 16.94 | 24.25, 4.92e-07 |
| `price_grid` | **20.88**, 1.19e-07 | 21.22 | 30.70, 4.42e-07 |

On real 3-D blocks — the shape ZFP is built for — A21H plus a generic field-split codec needs about
**half the bits of ZFP and is 4x more accurate**. This closes the "only 1-D arrays" objection: the
compression advantage is not a small-array artefact.

## 12. Class-bit ablation (does the second class bit pay?)

`results/class_bits.csv`, max absolute error over 400 values per dataset:

| dataset | `a21h14` (2 bits, 21 sig) | `a21h1u` (1 bit, uniform) | `a21h1h` (1 bit, hull) |
|---|---|---|---|
| `market_cents` | 1.19e-07 | **5.95e-08** | 9.51e-07 |
| `near_integer` | 1.48e-08 | 5.96e-08 | **7.44e-09** |
| `domain_telemetry` | 1.19e-07 | **5.94e-08** | 9.52e-07 |
| `domain_simulation` | 1.19e-07 | **5.94e-08** | 9.45e-07 |
| `synthetic_uniform_pm128` | 1.19e-07 | **5.96e-08** | 9.53e-07 |
| `adversarial` | 1.19e-07 | **0** | 8.35e-07 |

Both 1-bit variants round correctly (worst error 0.5000 ULP, 0 of 6000 samples above), so the
comparison is fair. `a21h1u` wins five of six datasets by 2x and is exact on the adversarial set;
`a21h1h` wins the integer-adjacent set by 2x. Neither wins everywhere: `a21h1h` is 8x off on
uniform data and `a21h1u` is 4x off on integer-adjacent data. `a21h14` is never worse than 4x the
best, which is the measured argument for keeping two class bits.

## 12a. Task-level ML: does training *in* the format change the model?

`results/ml_task_summary.csv` — 2 -> 16 -> 4 MLP, four overlapping clusters (sigma = 0.55), 60
full-batch epochs, weights rounded through the format **after every SGD step**, 5 seeds:

| format | mean test loss | acc | max abs weight deviation from float64 |
|---|---|---|---|
| float64 (reference) | 0.2382 +- 0.0065 | 0.917 | 0 |
| `p24` | 0.2382 +- 0.0065 | 0.917 | 4.9e-07 |
| `a21h14` | 0.2382 +- 0.0065 | 0.917 | 1.5e-06 |
| `a21h1u` | 0.2382 +- 0.0065 | 0.917 | 6.8e-07 |
| fp16 | 0.2382 +- 0.0065 | 0.917 | 1.5e-02 |
| **bf16 (control)** | **0.2412 +- 0.0068** | 0.917 | 1.3e-01 |

Training in A21H is indistinguishable from training in float64, and so is fp16 — while bf16, with an
8-bit significand, loses 1.3 % of test loss. The control is the point: the harness *can* see a coarse
format, so "no difference" for A21H is a result, not a dead experiment. **At >= 11 significand bits
the format is not an ML accuracy lever**; whatever A21H offers an ML pipeline is storage,
compression and exact accumulation, not model quality.

## 12b. Verification strength (P0 audit, v0.8.0)

| check | scope | result |
|---|---|---|
| exact path vs decode | 165,000 random codes, 6 formats | 0 mismatches (F-A16 re-verified, not assumed) |
| independent decoder | 400,000 random codes + all spec boundaries, 5 formats | 0 mismatches |
| nearest-code brute force | 80,000 targeted values, 4 formats (`results/nearest.csv`) | **0 counterexamples** |
| registry name parity | Python registry vs C sweep | 7/7 names present after `legacy.py` |
| CI native parity | enforced with `BZT_REQUIRE_NATIVE=1` | fails without `libbzt.so` (proved by moving it) |
| exhaustive driver invariants | `canonical + noncanonical == checked_canonical` | now checked per format |

What the audit changed in the *spec*: the ring payload split, the `n = 0` divergence between
variants, a normative section for the one-class-bit formats, and two wrong constants (`2^-51` →
`2^-50`, `2^-530` → `2^-529`). Four findings, all found by writing a second decoder — which is the
argument for having one.

## 12c. Verification strength (P1 audit, v0.9.0)

| check | scope | result |
|---|---|---|
| independent **encoder** | 20,820 values, 4 formats, 13 datasets (`results/independent_encode.csv`) | **0 disagreements** with the engine's code choice |
| ±2 ring window | every Voronoi cell interior of one representative cell per grid, 23.6M points (`results/ring_window.csv`) | worst \|r*−r0\| = **1** against ±2, 0 violations |
| C fuzz under ASan+UBSan | 1,000,000 random codes × 5 formats = 5M decodes | **0 failures, 0 sanitizer reports** |
| layout specials | ±inf, ±0, NaN, overflow, underflow for 4 layouts, Python **and** C | pass after F-S5 |
| tie-break | exact midpoints between neighbours, 4 formats | pass after F-S6 |

The independent encoder found two real defects within minutes (F-S5: `a21h14_n9` encoded infinity and
overflow as 2^512 because the canonical-infinity constant was hardcoded for E = 8; F-S6: the
one-class-bit encoder broke its own "even payload" tie-break). Both are fixed in Python and C, with
regression tests, and both are written up in `AUDIT_P1.md`.

## 12d. Zone width N = 5..9 (`results/zone_width.csv`)

Payload is 29 bits, so `N + F = 29`: one more zone bit is one less ring fraction bit.

| N | F | max abs, market_cents | max abs, near_integer | values inside the zone |
|---|---|---|---|---|
| 5 | 24 | 2.95e-08 | 3.63e-09 | 99 / 400 |
| 6 | 23 | 5.95e-08 | 7.44e-09 | 184 / 400 |
| **7** | **22** | **1.19e-07** | **1.48e-08** | **400 / 400** |
| 8 | 21 | 2.38e-07 | 2.96e-08 | 400 / 400 |
| 9 | 20 | 4.73e-07 | 5.96e-08 | 400 / 400 |

## 12d-bis. A22 / A23 — what a wider significand costs (`results/zone_split.csv`)

The brief's A22 (2 class + 7 exponent + 22 significand) and A23 (2 class + 6 + 23) are the same
2-class-bit family with the 29 payload bits split differently: a wider significand is bought with a
narrower zone.

| format | E | M | N | zone | ring fraction F |
|---|---|---|---|---|---|
| `a21h14` | 8 | 21 | 7 | [1,128) | 22 |
| `a22` | 7 | 22 | 6 | [1,64) | 23 |
| `a23` | 6 | 23 | 5 | [1,32) | 24 |

Measured on `near_integer` (400 values in [1,128)), split by whether the value is inside the format's
own zone:

| format | values in zone | max abs in zone | max abs outside |
|---|---|---|---|
| `p24` (binary32) | — | — | 3.81e-06 (whole range) |
| `a21h14` | 400 | 1.48e-08 | — |
| `a22` | 199 | **7.44e-09** | 7.62e-06 |
| `a23` | 99 | **3.63e-09** | 3.81e-06 |

Both halves of the trade-off are real: inside its zone `a22` is 2x more accurate than `a21h14` and
`a23` 4x, but outside it `a22` is 2x worse than binary32 (22-bit BODY against 24) and `a23` merely
ties it. On a dataset that spans [1,128) the whole-range max is what matters, so `a21h14` wins
(1.48e-08 vs 7.62e-06 / 3.81e-06). A22/A23 are `legacy` (v1.3 ring grid), kept as the ablation that
prices the zone width; they are not recommended formats.

P24's identity claim is now tested against the hardware itself: `tests/test_p24_ieee.py` compares
`encode` with `struct.pack("<f", x)` on 20,000 random doubles and 20,000 random codes — bit-for-bit,
including subnormals, ±0, ±inf and canonical NaN. P24 is a baseline, never a novelty claim.

## 12e-bis. Where the encoder's time goes (`make -C csrc profile`)

One number per operation invites guesses. Splitting the same encoder by input region
(1M values per row, best of 7, x86-64, gcc 14.2.0, `-O2`), before and after the fused candidate
pass of v0.9.3:

| path | v0.9.2 | v0.9.3 |
|---|---|---|
| hybrid, in-zone `[1,128)` uniform | 42.33 ns | **38.44 ns** (-9.2%) |
| hybrid, cents in-zone (`n + k/100`) | 43.07 ns | **39.59 ns** (-8.1%) |
| hybrid, integers in-zone | 19.54 ns | **14.67 ns** (-24.9%) |
| hull grid only, in-zone | 8.23 ns | **5.76 ns** (-30.0%) |
| hybrid, out-of-zone | 12.51 ns | 12.59 ns (unchanged) |

Three conclusions that cost experiments to reach:

1. **The neighbourhood window is not the cost.** Cutting it from +-2 to +-1 (6 candidates instead
   of 10) leaves the native fast path unchanged and moves the Python reference by 2%
   (119.6 -> 117.0 us/encode). The window is an insurance policy, not a bottleneck.
2. **The in-zone path costs ~26 ns more than the body-only path**, and integers — where the ring's
   `d = 0` branch returns early — cost half of that. The price is the candidate evaluation and the
   level branch chain.
3. **Fusing the two candidates** (one integer split, one level computation, shared by both grids)
   buys 8–9% in-zone, 25% on integers and 30% on the hull-only path. It also fixed two encoder
   defects that only exact arithmetic exposes (F-S8, F-S9 below).

The `bench_v14` row for `a21h14,encode` (a cents distribution) moved only 38.9 -> 38.6 ns across
the same change. That harness measures a different loop shape and we have not explained the gap;
the profile numbers above are the ones to trust because they isolate the region.

## 12e-ter. Tie hunting: the values random tests cannot reach

A tie between two candidate codes is a single point in a continuum, so 20 000 random values
never land on one and the tie-break rules (class rank, then payload parity, then code) go
untested by them. `benchmarks/tie_hunt.py` builds the values instead — the exact midpoint
between a code and its neighbour on each seam:

| seam | values | C vs Python | canonical |
|---|---|---|---|
| inside the hull grid (parity ties) | 401 | 0 differ | 401/401 |
| inside the uniform grid | 401 | 0 differ | 401/401 |
| hull vs uniform | 401 | 0 differ | 401/401 |
| hull vs BODY | 401 | 0 differ | 401/401 |
| uniform vs BODY | 401 | 0 differ | 401/401 |

"Canonical" is checked against a rival set built per value (the seeds the encoder itself would
use, plus their neighbours, plus the nearest BODY code of the same binade): the emitted code must
be the minimum of `(error, class rank, payload parity, code)`. Both implementations pass on all
2 005 values, which is the evidence that the F-S8/F-S9 fixes cover the general case and not just
the two values that exposed them. `tests/test_tie_hunt.py` runs the same generator on a small
grid so CI keeps the coverage.

## 12e. Native speed, in C (`results/native_bench.csv`)

2^20 values, 7 repeats, `-O2`, AMD EPYC 9B14 (nanoseconds per operation):

| format | encode | decode | add | mul | div | dot | accumulate |
|---|---|---|---|---|---|---|---|
| float32 (hardware) | 0.94 | 0.89 | 0.89 | 0.89 | 0.96 | 2.66 | — |
| `a21h14` | 45.2 | 8.0 | 64.7 | 68.7 | 45.0 | 30.4 | 27.9 |
| `a21h14_n9` | 43.6 | 7.3 | 64.9 | 65.1 | 62.4 | 31.4 | 24.4 |

Decode is ~9x hardware float32; encode and in-format arithmetic are ~50–75x, because arithmetic in a
software format means decode → operate in binary64 → encode.

## 13. What the numbers do not support

* "A21H is better than binary32": false in general, true only inside the zone for absolute error.
* "BZT is better for AI": false at equal bits (C13, C14).
* "BZT compresses better": false with generic codecs (C10, C11).
* "BZT is fast": only in C (38.6 ns), never in the Python reference (156 us).
* "BZT is novel": unverified (C16).
