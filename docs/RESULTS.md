# Results

All numbers below come from `results/accuracy.csv` and `results/speed.csv`, written by the run
recorded in `results/environment.txt` (AMD EPYC 9B14, 4 cores, Linux 6.8.0, CPython 3.13.15,
gcc 14.2.0). Regenerate with `./scripts/reproduce.sh`.

Reference: exact `Fraction`. No float is used in the measurement loop.

## Accuracy — maximum absolute error

| dataset | `p24` | **`a21h14`** | `q1616` | `posit32` | a21h vs p24 |
|---|---|---|---|---|---|
| uniform `[-1,1]` | 2.96e-08 | 1.19e-07 | 7.62e-06 | 1.86e-09 | **4.0x worse** |
| uniform `[-128,128]` | 3.81e-06 | 1.19e-07 | 7.62e-06 | 4.76e-07 | **32x better** |
| near-integer | 3.81e-06 | 1.48e-08 | 7.62e-06 | 4.74e-07 | **257x better** |
| market cents | 3.80e-06 | 1.19e-07 | 7.62e-06 | 4.73e-07 | **32x better** |
| log-uniform | 4.08e-07 | 1.18e-07 | 7.57e-06 | 2.88e-08 | 3.5x better |
| boundary list | 3.2e+30 | 1.33e+31 | 7.08e-06 | 9.99e+38 | see note |

## Accuracy — median absolute error

| dataset | `p24` | **`a21h14`** | `q1616` | `posit32` |
|---|---|---|---|---|
| uniform `[-1,1]` | 9.09e-09 | 2.92e-08 | 3.75e-06 | 4.85e-10 |
| uniform `[-128,128]` | 9.36e-07 | 5.89e-08 | 3.76e-06 | 1.13e-07 |
| near-integer | 9.92e-07 | **2.74e-09** | 4.00e-06 | 1.27e-07 |
| market cents | 9.72e-07 | **6.13e-08** | 3.76e-06 | 1.14e-07 |

## Relative error

| dataset | `p24` max rel | **`a21h14`** max rel | `q1616` | `posit32` |
|---|---|---|---|---|
| uniform `[-1,1]` | 5.48e-08 | 2.00e-07 | 7.5e-03 | 8.13e-09 |
| uniform `[-128,128]` | 5.56e-08 | 1.25e-07 | 5.22e-05 | 6.72e-09 |
| near-integer | 5.69e-08 | 1.22e-08 | 7.6e-06 | 7.30e-09 |
| market cents | 5.22e-08 | 3.77e-08 | 3.18e-06 | 6.92e-09 |

**Note on the boundary set.** `max_rel = 1` for `a21h14`, `q1616` and `posit32` comes from
values that underflow to zero (`1e-45` for A21H, `1e-9` for Q16.16, `1e-40` for posit32): a
value that becomes 0 has a 100 % relative error. That is a property of every format with a
finite range, at a different threshold each. The absolute columns for that set are dominated by
`1e38`-scale values, where absolute error is meaningless — read the relative column there.

## Speed — Python reference implementation (median of 5, IQR in brackets)

| format | encode ns | decode ns | exact add ns | dot ns |
|---|---|---|---|---|
| `q1616` | **1.68e+03** (67) | **631** (22) | **2.33e+03** | **3.06e+03** |
| `p24` | 7.54e+03 (212) | 3.66e+03 (100) | 5.58e+03 | 9.31e+03 |
| `posit32` | 1.27e+04 (153) | 7.35e+03 (90) | 9.18e+03 | 1.66e+04 |
| `a21h14` | 1.56e+05 (1.4e+04) | 4.27e+03 (113) | 7.16e+03 | 1.28e+04 |

These are *reference* timings: exact rational arithmetic in pure Python. They compare formats
under one implementation language. They are not a claim about achievable speed — the C
implementation of the same algorithm in BZT-CE32 v1.4 encodes in 44 ns and decodes in 8 ns.

## What the numbers say

1. **A21H is a zone format.** Inside `[1,128)` its absolute error is 32× lower than binary32 and
   up to 257× lower near an integer. Outside, it is 4× worse in relative terms.
2. **It never wins on relative error** except near integers. If a workload cares about relative
   error across the whole range, binary32 or posit32 is the better choice.
3. **It is slower than everything here in encode**, because exact candidate evaluation is
   expensive. The decode side is competitive with binary32 in the same language.
4. **Exact accumulation is the real product.** `(1 + 2^-32) - 1 = 2^-32` exactly, where binary32
   returns 0 — that property comes from the dyadic value set, and it holds for every finite
   A21H code, including the fine hull codes.

## Where this is not good enough

* No fp16 / bfloat16 / tf32 comparison: the ML question is answered against the wrong baselines
  (see `docs/ROADMAP.md` P7).
* No real dataset: every input set is synthetic, though shaped like a price feed.
* No cross-machine timing: the speed table is one CPU, one interpreter.
* No proof that `encode` is nearest for every input (`docs/PROOFS.md` M2).

## Price ledger example (`examples/price_ledger.py`)

10,000 trades, quantity 1..7, prices from `market_cents`; the notional is summed exactly in
each format and compared with the exact rational total.

| format | total notional | error vs exact | relative |
|---|---|---|---|
| exact | 2550046.7575305500 | 0 | 0 |
| **`a21h14`** | 2550046.7574605942 | **6.996e-05** | 2.74e-11 |
| `p24` | 2550046.7569133043 | 6.172e-04 | 2.42e-10 |
| `q1616` | 2550046.7579498291 | 4.193e-04 | 1.64e-10 |
| float64 (naive sum) | 2550046.7575305500 | 0 | 0 |

A21H is 8.8x closer to the exact total than binary32 here, because every price in the ledger is
inside the zone. The float64 row is exact for this particular sum; it is not exact in general,
which is why the accumulator exists.

## Machine-readable

* `results/accuracy.csv` — 24 rows: 6 datasets x 4 formats, max/mean/median/p90/p99/p99.9
* `results/speed.csv` — 4 rows with median and IQR
* `results/environment.txt` — the machine that produced them
* `results/REPORT.md` — the same tables, regenerated on every `reproduce-report`
