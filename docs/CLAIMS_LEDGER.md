# Claims ledger

Every claim this repository makes, with the evidence level, the data behind it, and the commit
that produced it. A claim without a row here does not exist.

Evidence levels (from the brief §2):

* **reproduced** — produced by a run in this repository, record in `experiments/records/`.
* **repo-confirmed** — produced by a run in a source repository, cited with its commit.
* **unverified** — asserted by an author or a README, not checked here.
* **theoretical** — derived, not measured.
* **future** — planned.

| # | claim | level | evidence | status |
|---|---|---|---|---|
| C1 | A21H's absolute error inside `[1,128)` is 32x lower than binary32 | **reproduced** | `results/accuracy.csv`, `synthetic_uniform_pm128`: 1.189e-07 vs 3.812e-06 | accepted |
| C2 | Near an integer it is 362x closer than binary32 (median) | **reproduced** | `near_integer`: 2.741e-09 vs 9.921e-07 | accepted |
| C3 | It is **4x worse** in relative error outside the zone | **reproduced** | `synthetic_uniform_pm1`: 2.004e-07 vs 5.476e-08 | accepted, published as a loss |
| C4 | It never exceeds half an ULP (correctly rounded) | **reproduced** | `max_ulp = 0.50` on every dataset and format | accepted |
| C5 | It keeps the `2^-20` absolute promise where binary32 breaks it | **reproduced** | `violations_2^-20`: a21h14 = 0, p24 = 197/400 in `[-128,128]` | accepted |
| C6 | Exact accumulation is exact for every finite A21H code | **reproduced** | `tests/test_compute_exact.py`, `test_regression_fa16.py` | accepted |
| C7 | The C implementation agrees with the Python reference bit for bit | **reproduced** | `tests/test_native_parity.py`: 40,000 cases, 0 mismatches | accepted |
| C8 | Native encode is 45.2 ns, decode 8.0 ns (tight in-C loop) | **reproduced** | `results/native_bench.csv` (`csrc/bench_v14`): `a21h14,encode,45.217`, `a21h14,decode,8.041`. **Corrected 2027-01-01 (second pass):** the row said 38.6 / 4.9, which are stale -- neither is in the cited file. A first correction replaced them with the *protocol* median (39.496 ns), which was also wrong: it changed the claim instead of fixing it to its own evidence. The file it cites says 45.2 / 8.0 and that is what the row now says. 39.5 ns remains the correct figure for the different protocol run in `native_protocol_summary.csv` | corrected |
| C9 | The Python reference encode is ~2,200x slower than the same codec in a C loop, and ~156x slower than the ctypes-wrapped call | **reproduced** | `results/speed.csv`: python 99,165.5 ns/value against native 635.1 ns/value = 156.1x; `results/native_bench.csv` gives the same codec at 45.217 ns/value in a tight C loop, so 99,165.5 / 45.217 = 2,193x. **Corrected 2027-01-01 (second pass):** the row said ~4,000x from 156,520 ns against 38.6 ns -- both stale. The two ratios are not in conflict: 635.1 is ns per call *through ctypes*, and the ctypes overhead measured here is ~590 ns/call | corrected |
| C10 | A21H codes compress **worse** than binary32 codes under zlib | **reproduced** | `results/compression.csv`: 28.56 vs 25.69 bits/value (telemetry) | accepted, published as a loss |
| C11 | Gorilla XOR does **not** help on noisy float telemetry | **reproduced** | 33.02 bits/value vs 32 raw | accepted, published as a loss |
| C12 | At 32 bits A21H beats 8/16-bit quantizers on error | **reproduced** | `results/quant.csv`: 1.19e-07 vs fp16 3.1e-2 vs int8 0.50 | accepted, with the budget caveat |
| C13 | It beats them **per bit** | **reproduced (negative)** | 16-bit fp16 gives 4.4e-04 relative; A21H needs 32 bits for 3.8e-08 | **rejected** — it does not |
| C14 | A21H is useful for neural-network storage | **reproduced (negative)** | `domain_activations`: fp16 at 16 bits gives 4.6e-04 max abs, int8 gives 7.5e-03, A21H at 32 bits 1.2e-07 — 4x the budget for a small gain | **rejected** for ML storage |
| C15 | The full 2^32 code space decodes without loss | **repo-confirmed** | BZT-CE32 `csrc/exhaustive`, commit `4c8f8d4`: `value_lost = 0`, counters sum to 2^32 | accepted, not re-run here (F-EC1-04) |
| C16 | The format is novel | **unverified** | no systematic prior-art search (`docs/PRIOR_ART_REVIEW.md`) | **not claimed** |
| C17 | A hardware implementation would be faster | **future** | none | not claimed |
| C18 | Energy per operation is lower | **future** | no energy meter available | not claimed |
| C19 | Compression (BZT-P/2L) beats ZFP/SZ3 | **unverified** | author's README only | not claimed; modules unavailable |
| C20 | QDI quantization improves model quality | **unverified** | author's repository only | not claimed; module unavailable |
| C21 | All 2^32 codes decode with no value loss, in this repository | **reproduced** | `results/exhaustive.csv`: 6 formats, `codes = 4294967296`, `value_lost = 0` | accepted — closes F-EC1-04 |
| C22 | `N = 7` is the smallest zone width that keeps a `2^-20` promise up to 128 | **reproduced** | `results/zone_width.csv`: violations 1186 (N=5), 780 (N=6), 4 (N=7..9) | accepted |
| C23 | `N = 7` also has the best in-zone precision among the widths that keep the promise | **reproduced** | median in-zone abs 5.90e-08 (N=7) vs 1.18e-07 (N=8) vs 1.60e-07 (N=9) | accepted |
| C24 | A wider zone buys absolute precision | **rejected** | in-zone median gets *worse* as N grows (1.32e-08 at N=5 → 1.60e-07 at N=9) | rejected — see C22/C23 |
| C25 | Field-split compression recovers the A21H deficit | **reproduced (partial)** | split+zlib: 31.24 vs 26.48 bits/value (price), 23.93 vs 23.51 (telemetry), **19.29 vs 19.96 (activations, A21H wins)** | partially accepted |
| C26 | The compression deficit is an alignment artefact | **rejected** | splitting helps A21H a lot (28.56 → 23.93 on telemetry) but binary32 improves too and still wins on 3 of 4 series | rejected |
| C27 | A21H + zlib beats ZFP 1.0.1 at the same absolute error bound on most series | **reproduced** | `results/compression.csv`: 4 of 6 series, e.g. `domain_simulation` 20.57 vs 29.11 bits/value at `2^-20` | accepted |
| C28 | ZFP beats A21H + zlib everywhere | **rejected** | ZFP wins on 2 of 6 series (`domain_telemetry` 27.20 vs 28.56, `synthetic_heavy_tail` 28.48 vs 31.04) | rejected |
| C29 | At equal rate (16 bits) fp16 is more accurate than ZFP on this data | **reproduced** | fp16 3.1e-02 vs ZFP@16 6.6e-02 on `market_cents`; 7.8e-03 vs 9.1e-03 on telemetry | accepted |
| C30 | A one-class-bit variant with 22 significand bits beats `a21h14` on every dataset | **rejected** | `results/class_bits.csv`: `a21h1u` wins 5 of 6 but loses `near_integer` (5.96e-08 vs 1.48e-08); `a21h1h` loses 5 of 6 | rejected — second bit kept |
| C31 | `a21h1u` is 2x more accurate than `a21h14` on most datasets | **reproduced** | 5.95e-08 vs 1.19e-07 on price, telemetry, simulation, uniform; exact on `adversarial` | accepted |
| C37 | An independent decoder, written from the spec alone, reproduces every decoded value | **reproduced** | `modules/numeric/independent.py` vs the engine: 400,000 random codes and all spec boundary codes, **0 mismatches**; `tests/test_independent_decoder.py` | accepted — scope: decode only |
| C38 | The ±2 ring search returns the nearest representable value | **measured (not proved)** | `results/nearest.csv`: 80,000 values, **0 counterexamples**; `results/ring_window.csv`: every Voronoi cell interior of a representative cell per grid (23.6M points, translation invariance), worst \|r*−r0\| = **1** against a window of ±2 | still not a closed proof; a seed jump between the three sampled interior fractions is not excluded |
| C39 | Python and C implementations agree on the format name set | **reproduced** | `tests/test_registry.py::test_every_name_the_c_harness_sweeps_exists_in_python` after `modules/numeric/legacy.py` registered `a21, a21_fix, a22, a23, a21h` |
| C35 | Training a tiny MLP in A21H changes its test loss versus float64 | **rejected** | `results/ml_task_summary.csv`: 0.2382 vs 0.2382 (5 seeds, identical acc 0.917) | rejected — no effect measured |
| C36 | The ML harness can detect a coarse format | **reproduced** | bf16 control: 0.2412 vs 0.2382 (+1.3 %), 1.3e-01 max weight deviation | accepted — control works |
| C33 | A21H + codec beats ZFP on 3-D fields at equal error bound | **reproduced** | `results/fields.csv`: 11.43 vs 24.20 bits/value on `smooth`, 15.38 vs 24.25 on `gradient`, 20.88 vs 30.70 on `price_grid`, all with 4x lower error | accepted |
| C34 | The A21H compression advantage is an artefact of small 1-D arrays | **rejected** | the advantage grows on `48^3` fields (worst case 1.5x, best 2.1x fewer bits) | rejected |
| C32 | The second class bit buys worst-case robustness | **reproduced** | `a21h14` is never worse than 4x the best on any of the six datasets; each 1-bit variant is 4-8x off on one | accepted |
| C40 | An encoder written from the spec alone chooses the same code as the engine | **reproduced** | `results/independent_encode.csv`: 20,820 values over 4 formats and 13 datasets, **0 disagreements**; `tests/test_independent_encoder.py` | accepted — canonicality, BODY-vs-ring and tie-break now have a second implementation |
| C41 | The one-class-bit family follows its documented tie-break | **rejected before v0.9.0, fixed** | F-S6: exact midpoint `372027207/16777216` gave `0x4B1657A3` (odd) instead of `0x4B1657A4`; `tests/test_specials_layout.py::test_ties_follow_the_documented_rule` | accepted after the fix — the defect is recorded in `AUDIT_P1.md` |
| C42 | Every layout encodes its own infinity, and overflow cannot land on a finite value | **rejected before v0.9.0, fixed** | F-S5: `a21h14_n9` encoded ±inf and overflow as `0x3FE00000` = 2^512 in both Python and C; `tests/test_specials_layout.py` | accepted after the fix — `canon_inf` is now derived from the layout |
| C44 | A22/A23 (wider significand, narrower zone) beat `a21h14` on their own zone and lose outside it | **reproduced** | `results/zone_split.csv`, `near_integer`: in-zone max abs 7.44e-09 (`a22`) and 3.63e-09 (`a23`) vs 1.48e-08 (`a21h14`); outside 7.62e-06 and 3.81e-06 vs binary32's 3.81e-06 | accepted as an ablation — whole-range `a21h14` still wins |
| C53 | The refine window can be +-1: the reference `bzt.c` already searched exactly six candidates and the ring-window scan bounds the offset at 1 | **verified, no speed claim** | `make -C csrc check` (1.6M values, 0 mismatches) with the +-1 window; protocol medians unchanged (38.84 vs 38.64 ns, IQR 0.69) | accepted |
| C54 | The native encoder's numbers are reproducible under 30 repetitions with median/IQR/raw samples and an environment manifest | **reproduced** | `python3 -m benchmarks.native_protocol --reps 30` -> `results/native_protocol_{raw,summary}.csv`, `results/native_protocol_env.json`; `docs/BENCHMARK_PROTOCOL.md` §8 | accepted |
| C55 | The in-zone *cents* distribution is 1.4 ns slower than uniform-random in-zone (39.96 vs 38.84 median, outside both IQRs), and the refine window is not the cause | **measured, unexplained** | `results/native_protocol_summary.csv`; +-2 -> +-1 refine cut did not move it | open |
| C51 | Both encoders are canonical at every candidate seam: 2 005 exact midpoint values across five seams, 0 cross-implementation differences, 0 non-canonical choices | **reproduced** | `python3 -m benchmarks.tie_hunt --per-grid 400` -> `results/tie_hunt.csv`; `tests/test_tie_hunt.py` | accepted |
| C52 | A branch-free level index (`1021 - exponent`, clamped) is not faster than the `d >= 0.5` branch | **negative** | `make -C csrc profile`: 38.54 vs 38.44 ns in-zone, variance ~4%; reverted | accepted |
| C56 | The ±1 candidate window is *sufficient by proof*, not by measurement: seed coordinate exact, seed level = containing band, farther levels ≥ 2^m2 half-steps away, adjacent levels one step apart | **proved** | `proofs/nearest_code.md` §5.1-5.5; `tests/test_proof_cases.py` checks the inequalities/identities for every level in exact rationals | accepted |
| C57 | A ±2 window is 4 wasted candidate evaluations: the reference already searched six codes and the proof bounds the offset at 1 | **proved + measured (no speed change)** | `proofs/nearest_code.md` §5.4; `make -C csrc check` 1.6M values 0 mismatches | accepted |
| C68 | The Z family's native encode cost equals A21H's and its native decode is 14% faster; the 15x Python gap does not survive in C | **measured** | `csrc/bench_z.c` → `results/native_z.csv` (2M values, median of 5): a21h14 31.5/16.1 ns, Z 33.5/13.9 ns. Corrects the "15x faster encoder" wording of 0.14.0, which is true of the Python path only | accepted — the README now labels the column "encode, Python" |
| C67 | The C implementation of all four Z members agrees with the Python engine bit for bit | **measured** | `csrc/zfamily.c`; `tests/test_c_zfamily.py`: 6,000 values and 6,000 codes per member, encode/decode/canonicity/specials/roundtrip, 0 mismatches | accepted; closes part of AUD-005 |
| C66 | Training a tiny MLP with weights rounded through any Z member does not change its test loss | **rejected (no effect)** | `results/ml_task_summary.csv`: 0.23818 for float64, p24, a21h14 and z4/z64/z128; bf16 control 0.24117 (+1.3%) shows the harness has power | rejected as an ML advantage; the formats are neutral, not better |
| C65 | No 32-bit format has relative error `2^-25` over `[2^-126, 2^128)`, and no 32-bit format has relative error `2^-24` there plus absolute error `2^-25` on `[1,2)` | **proved** (counting) | `proofs/limits.md` Theorems 1 and 3; `tests/test_limits.py` re-computes every integer in the note (2,155,872,256 vs 2^31, 8,388,608 short) | accepted — this is the reason a single "best everywhere" format does not exist |
| C64 | The Z members have absolute error `<= 2^-(k+1)` on `[1, 2^m)`, relative `2^-22` on `[0,1)` and `2^-23` above the zone, exact `±0/±inf/NaN`, and a code space monotone in value | **measured + proved by construction** | `modules/numeric/zfamily.py`; `tests/test_zfamily.py` (41 tests: bound and sharpness per member, nearest-ness, order, 20,000 random codes each, ladder check); `results/accuracy.csv`, `results/speed.csv`, `results/design_space.csv` | accepted. `z4` 3.70e-09 in `[1,4)` (2x over posit32, 32x over binary32 and A21H); `z64` 5.94e-08 on telemetry data (2x better than every other format); `z128` matches A21H's zone accuracy with a 15x faster encoder. Outside a member's zone the relative bounds apply and are worse than A21H's absolute ones — stated per member |
| C63 | A21H's code order is the value order only within a class; the spec's global claim was false | **measured** | `tests/test_order_claim.py`; two counterexamples, one with both codes canonical | corrected in v0.14.0 (AUD-008) |
| C62 | Python encode/decode/accumulate costs are measured under the same 30-repetition protocol as the native numbers | **measured** | `benchmarks/protocol.py` (30 reps, warmup, manifest), `results/speed.csv` (`repeats` column = 30), `docs/BENCHMARK_PROTOCOL.md` §8 | accepted — the Python encoder is slow (104.6 µs/value) and that is stated as the prototype cost it is |
| C61 | The encoding error is bounded by `2^-23` in the zone, `2^-49` in the deepest hull band, `2^-34` below it, `2^-22` relative outside the zone, and `2^-148` for subnormals | **proved** | `proofs/error_bound.md` (from the spec + P4); `tests/test_error_bound.py` checks each bound and its sharpness witness | accepted — the `2^-34` row is a limitation, not a strength |
| C60 | A third decoder, in a second language and integer-only, agrees with the engine on every sampled code | **measured** | `tools/refdec/refdec.cpp`; `tests/test_refdec_cpp.py`: 121,722 codes, 0 mismatches, exact `Fraction` equality. The two Python decoders were already cross-checked by `tests/test_independent_decoder.py` | accepted (an independent encoder check already existed as bisection in `modules/numeric/independent_encode.py`) |
| C58 | The layout has one normative source (`spec/a21h14.json`) and the Python and C constants are generated from it, not hand-copied | **measured** | `python3 tools/spec_gen.py --check` fresh; `tests/test_spec_generated.py`; `tools/layout_inventory.py` 6/6 identical | accepted (the C sources are still checked, not generated — AUD-001) |
| C59 | The golden vectors are derived from the specification, not from the implementation | **measured** | `spec/golden_vectors.csv` `source=spec`; the generator imports no engine code; every row re-derived by `_spec_decode` and then compared to both implementations | accepted |
| C48 | F-S8: the C encoder reported zero error when the uniform candidate wrapped into the next integer, so it could pick a code 2000x worse than the hull code it had | **fixed** (v0.9.3) | `tests/test_native_parity.py::test_wrap_band_choice_is_the_more_accurate_one`; before: `1.9999999403953268` -> `0x40800000` (2.0, err 5.96e-8) instead of `0x0076FFFF` (err 2.8e-14) | accepted |
| C49 | F-S9: the fast path had no payload-parity tie-break, so an exact tie kept the odd neighbour code; the canonical code is the even one | **fixed** (v0.9.3) | `tests/test_native_parity.py::test_encode_matches_python_at_ring_grid_midpoints` (grid midpoints are exact ties); `ring_refine` now compares exact int64 residuals | accepted |
| C50 | Fusing the two ring candidates into one split+level computation is 8–9% faster in-zone, 25% on integers, 30% on the hull-only path | **reproduced** | `make -C csrc profile`, same harness both sides; `results/` unaffected (codes identical) | accepted |
| C46 | The +-1 ring window emits the same code as the old +-2 window | **reproduced** | `benchmarks/window_cut.py` (also `tests/test_window_cut.py`): 40,000 awkward values — random bit patterns, hull and uniform grid midpoints, clamped deepest band — 0 differences; legacy formats (`a22`, `a23`, `a21`, `a21_fix`, `a21h_n5`, `a21h_n9`) encode-hash identical before and after | accepted |
| C47 | The neighbourhood window is not what makes the encoder slow | **reproduced** | `make -C csrc profile`: in-zone 42.4 ns vs out-of-zone 12.6 ns vs hull-only 8.3 ns; +-2 -> +-1 changes the native fast path by 0% and the Python reference by 2% | accepted, recorded as a negative result |
| C45 | P24 is bit-identical to IEEE binary32 | **reproduced** | `tests/test_p24_ieee.py`: 20,000 random doubles and 20,000 random codes against `struct.pack("<f")`, plus ±0/±inf/NaN/subnormal boundaries, **0 mismatches** | accepted — P24 is the baseline, not a new format |
| C43 | The native decoder is memory- and UB-clean on random codes | **reproduced** | `make -C csrc sanitize && ./fuzz_asan 1000000`: 5,000,000 decodes over 5 formats under ASan+UBSan, **0 failures, 0 reports** | accepted — fuzz only, not a proof of absence |

## How to check a row

```bash
bzt-ec1 benchmark --suite all          # rewrites results/*.csv and adds experiment records
bzt-ec1 experiment list                # what ran, on which commit, with which status
bzt-ec1 experiment verify              # are the records complete and from a clean tree?
python3 -c "import csv;print(list(csv.DictReader(open('results/accuracy.csv')))[0])"
```

## Rows that will be added next

| planned claim | how it would be measured | rejection criterion |
|---|---|---|
| zone width `N` is optimal at 7 | same tables for `N` in `{5,6,7,8}` | any `N` that dominates 7 on both error and speed |
| the 2-bit class field pays for itself | 1-bit class variant on the same tables | the 1-bit variant with 22 significand bits wins |
| field-split + zlib beats binary32 on price data | `results/compression.csv`, `split` rows | already measured: it does not (31.24 vs 26.48) |
| native decode is fast enough for streaming | throughput at 1e6 values/s | below that, the claim fails |

## v0.16.0 rows

| id | claim | evidence | bound / rejection |
|---|---|---|---|
| C69 | the selector ranks the Z family on its merits | `bzt-ec1 select --max-abs 1e-8` on `[1,2)` returns z4 (3.70e-09); `--max-abs 1e-7` on near-integers near 100 returns a21h14 (4.44e-13) | any workload where the ranking picks a format that violates a stated bound |
| C70 | Z `add`/`sub`/`mul`/`div` are correctly rounded | `tests/test_z_arithmetic.py::test_operations_are_correctly_rounded` (4 members x 200 pairs, exact reference) | any pair with `\|err\| > 0.5 ulp(result)` |
| C71 | Z `dot`/`sum` error does not grow with n | `tests/test_z_arithmetic.py::test_dot_error_does_not_grow_with_length` at n = 1, 10, 100, 1000 | any n where the error exceeds 0.5 ulp |
| C72 | every Z code is ordered by value and keeps its value | `bzt-ec1 exhaustive --z` (4 x 2^32 codes, `results/exhaustive_z.csv`): 0 order violations, 0 canonical mismatches, 0 values lost | a single counterexample |
| C73 | Z arithmetic costs no accuracy against the format grid | `dot` (one rounding) vs `dot_naive` (per-step) on n=256: the naive path is never better | a naive result closer to the exact value than the exact-accumulated one |

## v0.17.0 rows

| id | claim | evidence | bound / rejection |
|---|---|---|---|
| C74 | Z dot product keeps its error at the final rounding for any length | `results/ml_ops.csv`, `dot` rows n = 16 .. 4096: 1.4e-10 .. 9.7e-09 relative, against 2.9e-08 .. 7.6e-07 for sequential float32 | any n whose error exceeds the format grid (2^-22 relative) |
| C75 | per-step rounding is measurably worse than exact accumulation in the same format | n = 256: 5.5e-08 (per-step) against 9.7e-09 (exact) | a per-step result closer to exact than the exact one |
| C76 | the softmax max-subtraction matters for overflow, not for accuracy | logit scale 100: 12 non-finite outputs without it, 0 with it; at scale 1 and 10 both forms agree to 1.4e-08 | a scale where the unsubtracted form is finite *and* more accurate |
| C77 | exact accumulation keeps the increment a sequential float32 loses | 10,000 x 1e-3 onto 1e3: 0.29% lost against 7.5% (f32) and 4.4% (per-step z128) | an increment share below the final rounding |

## v0.18.0 rows

| id | claim | evidence | bound / rejection |
|---|---|---|---|
| C78 | every earlier generation is preserved with provenance | `archive/README.md` (three directories, two repositories, two commit hashes), `tests/test_archive.py` (49 modules compile, nothing is imported) | an archived module that no longer compiles, or a generation the README does not name |

## v0.19.0 rows

| id | claim | evidence | bound / rejection |
|---|---|---|---|
| C79 | the C arithmetic reproduces the Python reference bit for bit | `tests/test_c_zarith.py`: 4 members × 4 ops × 1,200 random pairs, the special matrix, the non-canonical corners, an exponent sweep, `sum`/`dot` at n ∈ {0,1,2,7,33,257,1000}; 68 tests | a single disagreeing code, in any test |
| C80 | the C path is 130-1,300× faster than the `Fraction` reference, and exact accumulation costs ~15× against a vectorised float32 dot | `results/c_arith.csv` (`bzt-ec1 benchmark --suite c-arith`): add 47 ns, mul 13 ns, div 29 ns, dot 13.2 ns/element; float32 dot 0.87 ns/element | the benchmark is one machine, scalar C; the Python rows are interpreter-bound and are not a claim about the format |

## v0.20.0 rows

| id | claim | evidence | bound / rejection |
|---|---|---|---|
| C81 | `fma` is correctly rounded (≤ 0.5 ulp) and bit-identical between the Python and C implementations | `tests/test_fma.py`: 2,000 triples per member against an exact `Fraction`, 600 random triples plus a 6³ special matrix per member for C-vs-Python | any triple above 0.5 ulp, or one disagreeing code |
| C82 | `fma` does **not** improve accumulation; `sum`/`dot` does | `tests/test_fma.py::test_fma_does_not_fix_accumulation_which_is_the_point`: per-step fma and per-step mul+add give the same total to the last bit, and one-rounding-at-the-end is 63× closer (9.92e-04 → 1.56e-05 at 2,000 steps) | if fma ever diverges from mul-then-add here, or if the ratio falls below 20× |
| C83 | `fma` wins on scalar cancellation | `tests/test_fma.py::test_fma_wins_when_the_sum_cancels`: mul-then-add worse on 1,999–2,000 of 2,000 triples, never better | the two-step path beating fma on a single triple |

| C84 | The two native timing files measure **different call paths**, not the same quantity | `results/native_bench.csv` = `c_tight_loop`, a tight in-C loop (`csrc/bench_v14`, no FFI): 45.217 ns/value. `results/speed.csv` = `python_ctypes_loop`, one `_native.encode` call **per value through ctypes**: 635.1 ns/value. Re-measured in this review: 643.5 ns/value over 30 repeats (`results/ctypes_overhead.csv`), reproducing the 635.1. The ~14x gap is ctypes FFI overhead, not a defect in either file. **Resolved, and the contradiction was the helper's arithmetic error:** `speed.py` calls `protocol.ns_per_op(enc, len(floats))`, which already divides by the sample size, so the helper dividing `635.1` by `300` again to get `2.117 ns/value` was wrong. No `21.4x` contradiction ever existed. | resolved |
