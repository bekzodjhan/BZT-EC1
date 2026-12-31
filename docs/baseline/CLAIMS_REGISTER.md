# Claims register — every audited claim, its class, its evidence, its status

Vocabulary from the master specification §0: **THEOREM** (proved), **EMPIRICAL RESULT** (measured,
reported with environment), **ENGINEERING OBSERVATION** (measured but about an artefact, not the
mathematics), **HYPOTHESIS** (not measured), **ANALOGY** (conceptual, no claim).

Status values: `verified-here` (re-run in this audit) · `verified-upstream` (an artifact or test in the
repository supports it; not re-run here) · `domain-limited` (true only inside a stated domain) ·
`withdrawn` (the repository itself retracts it) · `unsupported` (no evidence in any repository) ·
`open` (a test says it fails).

**Nothing in this table is a novelty claim.** Prior art is Phase 7 and has not been searched.

## A. Claims the master specification names

| id | claim | repo | class | evidence | status |
|---|---|---|---|---|---|
| C-001 | A21H covers all 2^32 codes, no code loses its value | CE32 | EMPIRICAL | `results/v1.4/exhaustive_v14.csv` (`value_lost` = 0, counters sum to 2^32); EC1 `csrc/exhaustive_z.c` | verified-upstream (not re-run: hours-long) |
| C-002 | A21H is 32× more precise than binary32 | CE32, EC1 | EMPIRICAL, **domain-limited** | `results/v1.4/accuracy.csv`: absolute error `2^-23` in `[1,128)`; EC1 `docs/KNOWN_LIMITATIONS.md` items 5–7: relative error 4× **worse** outside `[8,128)`, 7–27× worse on matmul/MLP | domain-limited: absolute error, in-zone, not "more precise" globally |
| C-003 | BZT-P guarantees max error ≤ tolerance | Teoriyasi | would be THEOREM | `bztp/codec.py` implements the scheme; `bztp/tests/test_codec.py` (160-test suite) tests implementation | **empirical only**; no formal proof of `h = 2·eb·(1−2^-20)` under stated assumptions found |
| C-004 | BZT-P compresses 10× | Teoriyasi | EMPIRICAL, dataset-specific | `bztx/results/compression.json`, `rivals.json`; `GAPS.md` G17/G18 | dataset-specific; the published gap to SZ3 was **corrected down** 14× → 3.1× |
| C-005 | QDI KV-cache saves memory at 5.25 bits | QDI | EMPIRICAL, **withdrawn** | `README.md:39` withdraws WP-24's headline; `README.md:59` still sells it | withdrawn; also "Experiment 2 (KV cache) is planned, not yet run" |
| C-006 | BZT is quantum technology | all | ANALOGY | no state space, no operators, no measurement model, no hardware/simulator accounting in any repo | unsupported → must be labelled analogy or removed |

## B. Numeric format (A21H / CE32 / EC1)

| id | claim | repo | class | evidence | status |
|---|---|---|---|---|---|
| N-01 | every 32-bit pattern decodes to a value or an explicit special, never a crash | CE32, EC1 | EMPIRICAL | CE32 2^32 sweep; EC1 `tests/test_exhaustive_sample.py` (200k codes) + ASan fuzz 200k | verified-upstream |
| N-02 | the code is order-isomorphic to the value within a class | CE32, EC1 | THEOREM (per class) + EMPIRICAL | `spec/a21h14.json` `order` block; `tests/test_order_claim.py`; 100,000-code check, 17,498 binary64-inseparable pairs | verified-upstream; **class-scoped** (AUD-008: the global claim was wrong and was fixed) |
| N-03 | C and Python agree bit for bit | CE32 | EMPIRICAL | 263,886 encode vectors + 4,030 decode + 20,000 comparator pairs | verified-upstream, **gate broken**: CI never builds `selftest_v14` (F-A15); the pytest parity test fails in a clean venv (1 failed today) |
| N-04 | C and Python agree bit for bit (EC1) | EC1 | EMPIRICAL | `tests/test_native_parity.py`, `tests/test_c_zfamily.py`, `tests/test_c_zarith.py`; CI runs with `BZT_REQUIRE_NATIVE=1` | verified-here (507 passed) |
| N-05 | exact accumulation is exact and correctly rounded | EC1 | EMPIRICAL | `tests/test_c_zarith.py` (bit-for-bit vs `Fraction`), `tests/test_compute_exact.py` | verified-here |
| N-06 | exact accumulation is exact and correctly rounded | CE32 | EMPIRICAL | — | **open**: F-A16 silent wrong answer reproduced (2.25 → 1.906e-19) |
| N-07 | near-integer accuracy 275,000× better than binary32 at `d = 1e-9` | CE32 | EMPIRICAL, domain-limited | `results/v1.4/accuracy_by_gap.csv` | verified-upstream; stated per-gap, not as a general claim |
| N-08 | ±2 candidate search always finds the nearest code | CE32 | HYPOTHESIS | F-A20: "±2 candidate window is sampled, not proven" | open — no proof, no exhaustive tie-break test |
| N-09 | `fma` improves accumulation | EC1 | EMPIRICAL | `tests/test_fma.py`: per-step fma == per-step mul+add to the last bit; `sum`/`dot` 63× closer | verified-here, claim **rejected** (fma is for scalar cancellation, not accumulation) |
| N-10 | format is usable for neural-network tensors | CE32, EC1 | EMPIRICAL | CE32 AUDIT §1.1 + §6 table (`32×32 matmul` 1.30e-03 vs 4.73e-05; `MLP forward` 8.11e-04 vs 4.09e-05) | verified-upstream, negative result |
| N-11 | the spec alone is sufficient to decode the A21H family | EC1 | EMPIRICAL | `tests/test_independent_decoder.py`; the exercise found three spec defects (N "5 bits" vs 7, one-class-bit formats unspecified, `n = 0` divergence) | verified-here; decode only, one language |

## C. Compression (BZT-P / BZT-2L)

| id | claim | repo | class | evidence | status |
|---|---|---|---|---|---|
| P-01 | BZT-2LP beats SZ3 on 25/30 channels at 1 % tolerance (median 1.39×) | Teoriyasi | EMPIRICAL | `bztx/results/rivals.json`, `docs/en/RIVALS.md` | verified-upstream; **asymmetry was fixed** (G17) but 0.1 % tolerance loses on 17/30 |
| P-02 | lossless mode is bit-exact | Teoriyasi | EMPIRICAL | `bztp/tests/test_codec.py::test_lossless_is_bit_exact` (zstd/lzma special blocks) | verified-here (160 passed) |
| P-03 | BZT-2L bitstream survives truncation/corruption | Teoriyasi | HYPOTHESIS | no fuzz test in the tree; `hpc/` has no fuzz either (G13) | open |

## D. Ring model (BZT-R)

| id | claim | repo | class | evidence | status |
|---|---|---|---|---|---|
| R-01 | a BZT-R code is 49 bits | Teoriyasi | THEOREM **with conditions** | `bztx/mathcheck.py` M7 CONDITIONAL: true only for `|n| < 2^24`, otherwise the code grows with the nucleus | domain-limited |
| R-02 | BZT-R encodes a value 1e-15 below an integer | Teoriyasi | EMPIRICAL | M5 CONDITIONAL (depends on precision parameter `P`) | domain-limited |
| R-03 | the ring encoder handles NaN and infinity | Teoriyasi | ENGINEERING | M6 **FAIL**: `ValueError`/`OverflowError` leak | open (P0-2) |
| R-04 | ring precision is achievable for every nucleus size | Teoriyasi | HYPOTHESIS | M4 CONDITIONAL | open |

## E. QDI

| id | claim | repo | class | evidence | status |
|---|---|---|---|---|---|
| Q-01 | int8 is at parity with micro-float at ~8.1 bits, and better below 8 bits | QDI | EMPIRICAL | `README.md` v0.30 table (`docs/PACKED_FORMAT.md`) | verified-upstream; this is the **surviving** claim |
| Q-02 | bit allocation beats uniform at equal total bits | QDI | EMPIRICAL + THEOREM (partial) | `proofs/round_bound.py` z3 (`PROOF OK`), `experiments/bound_alloc` | verified-here (proof re-ran) |
| Q-03 | token-level scores transfer to a real KV cache | QDI | HYPOTHESIS | synthetic/token-level experiment only; KV-cache experiment "planned, not yet run" | open |

## F. Governance claims

| id | claim | evidence | status |
|---|---|---|---|
| G-01 | every repository is MIT licensed | `LICENSE` in all four: "MIT License, Copyright (c) 2026 Xudoyberdiyev Bekzodjon Xamroqul o'g'li" | verified; GitHub's `NOASSERTION` is a detection artefact (worth a `LICENSE`-template diff in Phase 8) |
| G-02 | the test suite is green | see `TEST_BASELINE.md` | **not uniform**: CE32 1 failed, Teoriyasi 1 mathcheck FAIL (CI non-gating), QDI and EC1 green |
| G-03 | results are reproducible | each repo has a pinned requirements file except CE32 (none) | false for CE32 and for any `results/` CSV not regenerated in Phase 5 |
| G-04 | an independent implementation exists | EC1 `modules/numeric/independent.py` + `tests/test_independent_decoder.py` | **partly true, and better than assumed**: EC1 has a decoder transcribed from `docs/FORMAT_SPEC.md` that imports nothing from the engine, and it already caught three spec defects. It is still (a) the same language, (b) the same author, (c) decode-only, and (d) covers the A21H family, not the Z family |
| G-05 | a formal proof exists | QDI `proofs/round_bound.py` only | partially true: one z3-checked rounding bound, no proof of the BZT-P error bound, no proof of candidate-search optimality |
