# Execution backlog — phase-ordered PR queue with acceptance criteria

Rules for every item: one branch, one PR, a regression test, a changelog row, and a report that names
the command and its raw output. Nothing in the three audited repositories is deleted; superseded
material is marked, not removed. Items marked **[approval]** change structure or API and need the
owner's explicit go-ahead.

---

## Phase 1 — correctness freeze (highest value, smallest diffs)

| # | PR | repo | change | acceptance criteria |
|---|---|---|---|---|
| B-01 | `fix/f-a16-exact-accumulation` | CE32 | route every code through the format decoder in `ExactAccum.add_code_product` / `dot_exact_codes`; delete the `xfail` | `dot([0x2FF00000],[0x2FF00000]) == Fraction(9,4)`; the two former `xfail`s pass; a property test over 10,000 random code pairs matches `Fraction` decode products |
| B-02 | `fix/parity-uses-sys-executable` | CE32 | `sys.executable` in `tests/test_v14_parity.py:37`; build `selftest_v14` in CI | CI logs the vector count (263,886 encode / 4,030 decode); the test fails loudly when the binary is missing (closes F-A15) |
| B-03 | `fix/ci-gates-on-mathcheck` | Teoriyasi | `bztx.run_all` exits non-zero on any `FAIL`; CI stops printing the ids into an always-0 step | a synthetic FAIL record makes `run_all` exit non-zero; CI red on a seeded failure; `M6` closure tracked |
| B-04 | `fix/ring-specials` | Teoriyasi | decide and implement: typed `CodecError` or NaR; document in the ring spec | `M6` = PASS; `test_ring_specials.py` covers nan/±inf/both branches of the decision |
| B-05 | `docs/supersede-wp24` | QDI | mark every 5.25-bit sentence superseded in place; add `CLAIMS.md` keyed by claim id | a grep for the retired phrase finds only lines carrying `superseded-by`; `CLAIMS.md` lists WP-13…WP-24 with status |
| B-06 | `fix/empty-block-warning` | Teoriyasi | specify the empty-block case; the `tol * (max-min)` warning becomes a defined branch | no `RuntimeWarning` in the suite; a test asserts the empty-block encoded size and decoded value |
| B-07 | `chore/pin-test-env` | CE32, EC1 | committed `requirements-test.txt` + a `TEST_BASELINE` row with the exact totals and env | the documented total matches a fresh-venv run to the item (see P2-1) |

## Phase 2 — specification-first (**[approval]** for the CE32 reduction)

| # | PR | repo | change | acceptance criteria |
|---|---|---|---|---|
| B-08 | `spec/adr-one-source-of-truth` | EC1 | ADR: EC1 normative, CE32 becomes artifacts + pointer, Teoriyasi keeps theory, QDI keeps experiments | ADR merged with the decision, the rejected options and the migration order |
| B-09 | `spec/a21h-canonical-json` | EC1 | CE32's two layouts (`a21h14`, `a21h14_n9`) and the Z family in one schema; generated C headers and vectors | `tools/spec_gen.py --check` green in **both** repos; a drift test fails if CE32's constants disagree |
| B-10 | `spec/golden-vectors` | EC1 | input → bits → value → status vectors for every layout, including reserved codes | every vector reproduced by EC1 Python, EC1 C, the independent decoder |
| B-11 | `spec/bztp-normative` | Teoriyasi | `h`, `b`, quantizer, reconstruction, fallback and special values as a normative section with the assumptions listed | a reader can implement from the text alone; the independent-decoder trick applied to BZT-P |

## Phase 3 — independent implementations

| # | PR | repo | change | acceptance criteria |
|---|---|---|---|---|
| B-12 | `feat/independent-decoder-z` | EC1 | extend `modules/numeric/independent.py` to the Z family | 200,000 random codes agree with the engine, or every disagreement is a documented spec ambiguity |
| B-13 | `feat/kotlin-decoder` | EC1 | a Kotlin decoder written from `spec/` only (no Python import) | differential test over 1,000,000 codes; byte-identical vectors |
| B-14 | `feat/independent-arithmetic` | EC1 | a second `add`/`mul`/`dot` path (e.g. `mpmath`/`gmpy2` or C++ `__int128`-free) | bit-for-bit vs the reference on the existing 68-test parity corpus |

## Phase 4 — proof package

| # | PR | repo | change | acceptance criteria |
|---|---|---|---|---|
| B-15 | `proof/a21h-partition` | EC1 | class partition totality + disjointness as a theorem with a machine check over 2^32 (symbolic, not sampled) | proof file + a checker that fails if a code maps to two classes |
| B-16 | `proof/candidate-search` | EC1, CE32 | prove or refute the ±2 window (N-08/F-A20) | either a proof that the window suffices, or an exhaustive counter-example that widens it; no third outcome |
| B-17 | `proof/bztp-bound` | Teoriyasi | the error bound as theorem + implementation-error separation (ideal vs IEEE float) | statement, assumptions, proof, and the float-error term bounded separately |
| B-18 | `proof/dossier-index` | EC1 | theorem status table: proved / conditional / empirical / withdrawn, per id | every theorem in `docs/PROOFS.md` has a status and a machine check or a stated gap |

## Phase 5 — reproducible experiments

| # | PR | repo | change | acceptance criteria |
|---|---|---|---|---|
| B-19 | `bench/verify-artifacts` | CE32, EC1 | checksum + provenance for every committed `results/` CSV; a job that re-derives one row end to end | a `results/PROVENANCE.csv` mapping file → commit → env → command; one row reproduced in CI |
| B-20 | `bench/pinned-30-runs` | EC1 | 30 independent runs, warm-up separated, median/IQR/p5/p95 | the table in `docs/RESULTS.md` regenerated from the raw JSON, no hand-typed cells |
| B-21 | `bench/fair-baselines` | EC1 | float16/bf16/posit/PT-Float at equal precision and equal budget | one table, one tolerance, one dataset manifest, one machine |
| B-22 | `exp/qdi-real-kv` | QDI | real inference engine, 2 model families × 2–3 sizes, KV-cache quantized in place | perplexity + task metric + prefill/decode latency + **actual packed bytes**, or the experiment is labelled "not run" |

## Phase 6 — optimisation (only after correctness freeze)

| # | PR | repo | change | acceptance criteria |
|---|---|---|---|---|
| B-23 | `perf/simd-encode` | EC1 | profile-guided SIMD for the encoder; reference path kept | differential test vs the reference on 10^6 vectors; speed report with the environment |
| B-24 | `perf/fused-dot` | EC1 | fuse the split into the accumulation loop (12-limb accumulator is the current bottleneck) | bit-identical results, measured ns/element |

## Phase 7 — prior art and publication

| # | PR | repo | change | acceptance criteria |
|---|---|---|---|---|
| B-25 | `research/prior-art-matrix` | EC1 | the eight-source search of `PRIOR_ART_PLAN.md` | matrix in `docs/`, claim downgrades applied, query log committed |
| B-26 | `paper/manuscript-draft` | EC1 | abstract → method → theory → experiments → limitations, with the claim register as the spine | every numeric sentence cites a row in `results/` |

## Phase 8 — release

| # | PR | repo | change | acceptance criteria |
|---|---|---|---|---|
| B-27 | `release/v1.0-gate` | EC1 | gate checklist: stable spec, independent decoder, CI, compatibility, docs, reproducible tests | every box ticked with a link, or the release stays 0.x |
| B-28 | `chore/licence-and-citation` | all | canonical MIT text, `CITATION.cff`, DOI strategy, `SECURITY.md`, `CONTRIBUTING.md` | GitHub detects MIT; `CITATION.cff` validates |

---

## Ordering rationale

1. Phase 1 first because P0-1 is a silent wrong answer and P0-3 is a gate that cannot fail: both are
   cheap and both corrupt everything measured downstream.
2. Phase 2 before Phase 3 because an independent decoder written against an ambiguous spec measures
   the ambiguity, not the implementation (EC1 already learned this: three spec defects surfaced).
3. Phase 4 before Phase 5 because a benchmark of a format whose optimality is unproven can be
   superseded by one exhaustive counter-example (see B-16).
4. Phase 6 last: profiling before correctness freeze is how silent wrong answers get faster.
5. Phase 7 before publication, always. No "first", no "novel", no "unprecedented" until B-25 merges.

## What needs the owner's approval before starting

- B-08 (the ADR that makes CE32 non-normative) — structural.
- B-09/B-10 if they change a layout or a value set (e.g. the recommended v1.5 "drop `n = 0` ring
  codes" from EC1's `KNOWN_ISSUES.md` F-EC1-01).
- B-13 language choice for the independent decoder (Kotlin is proposed because the owner ships an
  Android client; C++ is the alternative).
- B-22 requires a model download and GPU/CPU-hours outside this sandbox.
