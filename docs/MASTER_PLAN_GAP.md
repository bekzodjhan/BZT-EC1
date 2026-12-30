# Master plan (30 Dec 2026) — status in this repository

The plan `BZT_EC1_Professional_Research_Improvement_Master_Plan_UZ_EN.docx` lists P0 items and a
release gate. This page maps each one to the evidence that exists **here**, and says plainly what
does not exist yet. No item is marked done without a command or a file behind it.

Scope note: the plan covers BZT-CE32, BZT-P, BZT-2L, BZT-R32 and QDI as well. Those live in other
repositories; this page only claims what BZT-EC1 itself contains.

## P0 — correctness

| plan item | status here | evidence | what is still missing |
|---|---|---|---|
| **P0-F16** A21H codes decoded with binary32 assumptions → silent wrong answer | **fixed** | `modules/compute/exact.py` uses the format's own `dyadic()` hook; `tests/test_regression_fa16.py` | a format-tagged *decode* API at the boundary (`fmt.decode` is tagged already; the accumulator refuses non-dyadic values with `UnsupportedValue`) |
| **P0-F13** exhaustive driver assumed `noncanonical == 0` | **fixed** | `benchmarks/exhaustive.py` reports `codes`, `value_lost`, `noncanonical`, `ok` separately; `.github/workflows/exhaustive.yml` fails on any `ok = False` | the 2^32 sweep runs nightly, not per push (~4 min/format) |
| **P0-F15** CI does not run C/Python parity | **fixed** | `.github/workflows/ci.yml`: build, `selftest`, ASan+UBSan fuzz, `pytest` with `BZT_REQUIRE_NATIVE=1` | fuzzing is the C harness only; no `atheris`/libFuzzer coverage of the Python API |
| **P0-F17** registry misses variants | **fixed** | `core/registry.py`; `tests/test_registry.py` checks every name the C harness sweeps exists in Python, and that legacy names are flagged | registry does not yet carry encoder/decoder capabilities per format (plan asks for `capabilities`) |
| **P0-F20** ±2 window is empirical, no nearest-code proof | **fixed** | `proofs/nearest_code.md` §5: seed arithmetic exact, seed level = containing band, no farther level within a factor `2^m2` of half a step, adjacent levels meet one step apart → ±1 window suffices. `tests/test_proof_lemmas.py`, `tests/test_proof_cases.py`, plus the exhaustive scans (8.4M Voronoi interiors, 0 violations) | the proof is human-checked, not machine-checked; a Lean/Coq formalisation would close the last gap |

## P1 — formalisation and benchmarks

| plan item | status here | evidence | what is still missing |
|---|---|---|---|
| design-space limits and the Z family | **done** (v0.14.0) | `proofs/limits.md` (3 counting theorems), `tests/test_limits.py`, `modules/numeric/zfamily.py` (`z4`, `z16`, `z64`, `z128`), `tests/test_zfamily.py` (41 tests), `tools/design_space.py`, `results/design_space.csv` | `z4` wins the zone (3.70e-09, 2x over posit32, 32x over binary32/A21H); `z64` halves the error on telemetry data; `z128` matches A21H's zone with a 15x faster encoder and a monotone code space. Each member loses relative accuracy outside its zone — Theorem 3 says that is structural |
| Python benchmarks under the 30-repetition protocol (roadmap Phase 4) | **done** (v0.13.0) | `benchmarks/protocol.py` (30 reps, warmup, manifest with commit/dirty/spec hash), `results/speed.csv` `repeats=30`, `docs/BENCHMARK_PROTOCOL.md` §8, `tests/test_benchmark_protocol.py` | energy is still unmeasured; the Python encoder's 104.6 µs/value is a prototype cost, not a format property |
| encoding error bound (roadmap Phase 2, master plan P1) | **done** (v0.12.0) | `proofs/error_bound.md`: five theorems with sharpness witnesses; `tests/test_error_bound.py` | the bound near an integer is `2^-49` only inside `[2^-33, 2^-32)`; below that it degrades to `2^-34`. The roadmap's hoped-for `2^-50` is **not** achieved — documented rather than claimed |
| independent decoder (roadmap Phase 3: "Kotlin or C++") | **done** (v0.11.0) | Python: `modules/numeric/independent.py` + `tests/test_independent_decoder.py` (20k random + boundaries). C++: `tools/refdec/refdec.cpp` (integer-only) + `tests/test_refdec_cpp.py` (golden, structured, 65,536 contiguous, 50k random, 1,024 level codes — 0 mismatches). Encoder: `modules/numeric/independent_encode.py` (bisection on the exact decode) + `tests/test_independent_encoder.py` | no Kotlin implementation; the encoder check is bisection-based, not an independent encoder |
| versioned format specification | **done** (v0.10.0) | `spec/a21h14.json` (normative), `generated/a21h14_layout.{py,h}` (emitted, hash-stamped), `spec/golden_vectors.csv` (spec-derived), `tools/spec_gen.py`, `tools/layout_inventory.py`, `tests/test_spec_generated.py`, `reports/audit/ISSUE_REGISTER.md` | the C `afmt` initialisers are *checked* against the spec, not *generated* from it (AUD-001/AUD-002); a Kotlin copy does not exist in this repo |
| error-bound theorems | **partial** | `docs/PROOFS.md` P1–P3, `docs/RESULTS_SUMMARY.md` | a written proof for the *ring* bound `2^-33` in the deepest level |
| independent reference decoder | **done** | `modules/numeric/independent.py`, `independent_encode.py`, `tests/test_independent_decoder.py`, `results/independent_encode.csv` (52 rows, 0 disagreements) | it is Python; a different *language* would be stronger |
| benchmark protocol §6 (≥30 reps, median/IQR, raw, env) | **done (native path)** | `benchmarks/native_protocol.py`, `results/native_protocol_raw.csv`, `docs/BENCHMARK_PROTOCOL.md` §8 | the Python-side suites still use 5 runs; the same harness should wrap them |
| tie-break rule documented and tested | **done** | `proofs/nearest_code.md` §6, `benchmarks/tie_hunt.py`, `tests/test_tie_hunt.py` (2,005 seam values) | — |
| bilingual documentation | **partial** | this file, `README_UZ.md` | `SPEC_UZ.md`, `ALGORITHM_UZ.md`, `BENCHMARKS_UZ.md`, `VALIDATION_UZ.md`, `CHEKLOVLAR_UZ.md` do not exist yet |
| Evidence Cards for README claims | **partial** | `docs/CLAIMS_LEDGER.md` (C1–C55) is the ledger; each claim has a command | the ledger is not linked from every README sentence, and has no uniform card format |
| packaging: clean-venv install, `py.typed`, minimal deps | **partial** | `pyproject.toml` with `[test]` extra; CI installs pytest only | no `py.typed`, no clean-venv job in CI |

## Not claimed here

- Compression (`bzt-p`, `bzt-2l`) and QDI/KV-cache claims: unavailable in this repo, marked so in
  the README status table.
- GPU performance: never measured here; no claim is made.
- Novelty: no class above **N2 (constrained method)** is claimed for A21H. The nearest published
  relatives (posit/tapered precision, Kulisch accumulators) are recorded in
  `docs/PRIOR_ART_REVIEW.md`; the plan's protocol §3 is the gate for anything stronger.

## The next three things, in order

1. ~~Write the analytic proof of §5~~ — done in v0.9.6 (`proofs/nearest_code.md` §5.1-5.5).
2. Machine-readable spec: move the bit layout and the grid constants into one file that Python,
   C and the Android/Kotlin copy all read or generate. Three hand-maintained copies is a bug
   factory, and F-S8/F-S9 both lived in that gap.
3. Extend `benchmarks/native_protocol.py`'s statistics to the Python suites so §6 of the plan is
   satisfied for every number in `results/`, not only for the native encoder.
