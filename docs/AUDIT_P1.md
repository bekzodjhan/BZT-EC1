# AUDIT P1 — canonicality, layout-dependent specials, and a measured ring window

Follow-up to `AUDIT_P0.md`. Same method: nothing is accepted because a document says so; every claim
below comes with a test, a CSV or a command that reproduces it.

Version: v0.9.0. Suite at the time of writing: **235 tests, 0 failures**.

---

## 1. F-S5 (new, real bug) — infinity was hardcoded to the E = 8 layout

**Symptom.** `a21h14_n9` (E = 10, M = 19, bias 511) encoded `+inf`, `-inf` and every overflow as
`0x3FE00000`. Under that layout `0x3FE00000` means `E = 511`, `m = 0`, i.e. **2^512**, not infinity.
`encode(2^2000)` returned a finite number, and `inf → encode → decode` came back as `2^512`.

**Cause.** `modules/numeric/engine/v14.py` had `CANON_INF = (BODY << 29) | (0xFF << 21)`, and
`csrc/bzt.h` had `BF_V14_CANON_INF 0x3FE00000u`. The layout struct was parameterised everywhere
*except* here.

**Why the existing tests could not see it.** `tests/test_native_parity.py` compares C against Python,
and both implementations carried the same wrong constant, so they agreed. Only an encoder derived
from the *layout* (F-S5 was found by `modules/numeric/independent_encode.py`) disagreed.

**Fix.** `V14Format.canon_inf` computes `(BODY << CLASS_SHIFT) | ((2^E - 1) << M)` from the layout;
`bf_encode_v14` does the same in C. Verified: `0x3FF80000` for n9, `0x3FC00000` for `a21h1*`,
`0x3FE00000` unchanged for a21h14.
Regression: `tests/test_specials_layout.py::test_infinity_is_the_layout_s_own_code` and
`::test_overflow_roundtrip_is_not_finite`, plus a native-parity case for ±inf.

**Blast radius.** Every n9 result that involved |x| ≥ 2^512 or a special value. The submitted
datasets are all below 10^6, so the accuracy tables are unaffected; the special-value contract was
broken and is now covered.

## 2. F-S6 (new, real bug) — the one-class-bit encoder ignored its own tie-break

**Symptom.** On an exact tie between two ring codes, `a21h1h` / `a21h1u` returned the first
candidate (`seed - 1`, often an odd payload). Spec §1 asks for the full key: nearest, then lowest
class rank, then **even** payload LSB.

**Evidence.** Midpoint of `r` and `r + 1` in cell 1: value `372027207/16777216`. Engine before the
fix: `0x4B1657A3` (odd). Independent encoder: `0x4B1657A4` (even). Both equidistant.

**Fix.** `_encode_ring` compares `(distance, r & 1, r)`; the BODY-versus-ring step keeps class rank
(the class-0 code wins a tie, as before, because rank 0 < 1).
Regression: `tests/test_specials_layout.py::test_ties_follow_the_documented_rule` and
`tests/test_independent_encoder.py::test_tie_break_on_exact_midpoints`.

## 3. Independent encoder — the canonicality cross-check

`modules/numeric/independent_encode.py` answers "which code should this value get" from the spec
alone: `floor(log2)` and round-half-even for BODY, **bisection on the exact decode** for the ring
(no seed, no window, no shared constants), then the documented tie-break key.

Result on 13 datasets × 4 formats (`results/independent_encode.csv`):

| metric | value |
|---|---|
| values compared | **20,820** |
| identical codes | **20,820** |
| disagreements | **0** |
| datasets with any disagreement | **0 / 52** |

This is the first time the *choice* of code is checked by a second implementation. It found F-S5
and F-S6 within minutes of being run, which is the argument for keeping it.

## 4. The ±2 ring window — now measured over the whole fraction space

`_ring_candidates` searches `r0 - 2 .. r0 + 2`. Whether that window always contains the nearest ring
index was an open claim (C38). `benchmarks/ring_window.py` measures it exactly:

* translation invariance: inside the zone `|(n + u(r)) - (n + u_x)| = |u(r) - u_x|`, so the nearest
  **index** does not depend on the cell `n` — one cell covers all 127;
* both maps are re-derived in exact integers and checked against the engine's `u_of_r` / `r_of_u`
  (2,000 random samples per grid, mismatch aborts the run);
* every Voronoi cell interior of one representative cell is tested at 1/4, 1/2 and 3/4 of the gap.

`results/ring_window.csv`:

| format | grid | cells scanned | worst \|r* − r0\| | points over the window |
|---|---|---|---|---|
| a21h14 | hull | 4,194,304 | **1** | 0 |
| a21h14 | uniform | 4,194,304 | 0 | 0 |
| a21h14_n9 | hull | 1,048,576 | **1** | 0 |
| a21h14_n9 | uniform | 1,048,576 | 0 | 0 |
| a21h1h | hull | 8,388,608 | **1** | 0 |
| a21h1u | uniform | 8,388,608 | 0 | 0 |

23.6 million interior points, worst offset 1, window ±2 → **margin of one**, no violation.

Remaining gap, stated plainly: a point *between* the three sampled fractions could in principle see
`r0` jump if the seed function were discontinuous there. The seed is a monotone step function of `u`
with jumps at grid points, and at grid points the offset is 0 or 1 by construction, but this is a
measured statement, not a closed proof. C38 is upgraded from `open` to
`measured (23.6M points, margin 1)`, not to `proved`.

## 5. C path under address and UB sanitizers

`make -C csrc sanitize` builds `libbzt_asan.so` and `fuzz_decode.c` with
`-fsanitize=address,undefined`, then walks random codes through decode, encode, decode for
`a21h14`, `a21`, `a21_fix`, `a22`, `a23`:

```
./fuzz_asan 1000000
fuzz: 1000000 codes, 5000000 decode, 3756620 roundtrip, 2400074 canonical,
      6993 inexact (within 1 format ULP), 0 failed
```

No ASan or UBSan report. NaN and ±inf survive, overflow cannot come back finite (that check is what
F-S5 needed).

The `inexact` counter is not a failure: the ring grid is finer than a double near the top of the
zone (|x| in [64,128) at a 2^-49 step needs 56 bits, a double keeps 53). Measured on random codes:
1.2 % of `a21h14` codes, 1.1 % of `a21h14_n9`, 3.0 % of `a21h1h`, 0 % of `a21h1u`. The Python path
keeps a `Fraction` and round-trips those exactly; the C path takes a `double`, so it cannot. This is
a property of the C API, not of the format, and it is now written down in `KNOWN_LIMITATIONS.md`.

## 6. Native speed, in-C (no ctypes in the loop)

`results/native_bench.csv`, one binary, `-O2`, 2^20 values, 7 repeats, AMD EPYC 9B14:

| format | encode | decode | add | mul | div | dot | accumulate |
|---|---|---|---|---|---|---|---|
| float32 (hardware) | 0.94 ns | 0.89 ns | 0.89 ns | 0.89 ns | 0.96 ns | 2.66 ns | — |
| a21h14 | 45.2 ns | 8.0 ns | 64.7 ns | 68.7 ns | 45.0 ns | 30.4 ns | 27.9 ns |
| a21h14_n9 | 43.6 ns | 7.3 ns | 64.9 ns | 65.1 ns | 62.4 ns | 31.4 ns | 24.4 ns |

Decode is ~9× hardware float32; encode and arithmetic are ~50–75×. The arithmetic rows are the
honest "software format" cost: decode both operands, operate in binary64, encode the result.

> **Drift note (2027-01-01).** This table is a snapshot of the P1 run (`-O2`, 2^20 values, 7 repeats)
> and is kept as written. Five of its cells no longer agree with the current
> `results/native_bench.csv`, which has been regenerated since:
>
> | format | op | this table | current CSV |
> |---|---|---|---|
> | float32 | div | 0.96 ns | 1.102 ns |
> | a21h14_n9 | add | 64.9 ns | 64.657 ns |
> | a21h14_n9 | div | 62.4 ns | 62.725 ns |
> | a21h14_n9 | dot | 31.4 ns | 30.417 ns |
> | a21h14_n9 | accumulate | 24.4 ns | 24.700 ns |
>
> The other 16 cells match to the displayed precision. I have not rewritten the numbers: this
> document is the record of one run, and editing it would destroy that record. What is missing is a
> statement of *which* build produced `native_bench.csv` -- see C84 in `CLAIMS_LEDGER.md`, which
> records the same unresolved question for the encode row. Until a run is pinned to a build, no
> single table should be quoted as the current cost.

## 7. Zone-width sweep N = 5..9 (the O1 trade-off)

`results/zone_width.csv`, same datasets, `a21h_nN` (payload 29 bits, so `N + F = 29`):

| N | F | max abs error, market_cents | max abs, near_integer | zone coverage of the dataset |
|---|---|---|---|---|
| 5 | 24 | 2.95e-08 | 3.63e-09 | 99/400 values in zone |
| 6 | 23 | 5.95e-08 | 7.44e-09 | 184/400 |
| 7 | 22 | 1.19e-07 | 1.48e-08 | 400/400 |
| 8 | 21 | 2.38e-07 | 2.96e-08 | 400/400 |
| 9 | 20 | 4.73e-07 | 5.96e-08 | 400/400 |

Every extra zone bit costs one ring fraction bit and doubles the absolute error. N = 7 is the
smallest width that covers the market data; N = 9 buys reach (zone [1,512)) for 2× the error. This
is the honest statement of the trade-off, not a claim that N = 7 is optimal for all inputs.

## 8. Baselines that could not be measured

`pip download sz3 / mgard / sperr` → `ERROR: No matching distribution found` for all three (no
PyPI wheels, and no source build attempted). No numbers are claimed for them. ZFP remains the one
real compression baseline in `results/compression.csv` / `fields.csv`.

---

## What is still open

| id | item | status |
|---|---|---|
| C38 | ±2 window | **measured** (23.6M points, margin 1) — not proved |
| — | independent encoder for `p24`, `q1616`, `posit32` | not written |
| — | SZ3/MGARD/SPERR baselines | unavailable, no numbers claimed |
| — | hardware / SIMD / GPU path | L0, nothing claimed |
| — | C API is double-based | documented; 1–3 % of codes cannot round-trip |
