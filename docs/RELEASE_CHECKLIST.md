# Release checklist

Definition of Done from the brief (§18), mapped to what actually exists. `[x]` means a file or a
command in this repository proves it; `[ ]` means it is not done and the reason is given.

## Per-module documentation

- [x] every format declares task, domain, limits and error contract
      (`Format.describe()`, `docs/FORMAT_SPEC.md`)
- [x] every unavailable module declares its acceptance condition (`modules/*/__init__.py`,
      `bzt-ec1 list-modules`)

## Claims

- [x] every claim is bound to evidence in `docs/CLAIMS_LEDGER.md` (20 rows, 4 rejected)
- [x] negative results are published (C10, C11, C13, C14)
- [ ] no novelty claim exists anywhere — by design, since no prior-art search was done
      (`docs/PRIOR_ART_REVIEW.md`)

## Benchmarks

- [x] reproducible: seeded generators, checksums, environment manifest, exact command
- [x] raw results stored (`results/*.csv`), report regenerated from them
- [x] one immutable record per suite (`experiments/records/*.json`), `bzt-ec1 experiment verify`
- [ ] fair comparison against the strongest baselines: **mostly done** — fp16/bf16/fp8/fp4/int8/int4,
      Gorilla/zlib/BFP/field-split and **ZFP 1.0.1** are measured; SZ3/SPERR/MGARD and GPTQ/AWQ
      are not
- [ ] cross-machine and cross-compiler numbers

## Tests and CI

- [x] unit, property, exhaustive-sample, fuzz, regression, parity tests (173 tests)
- [x] **full 2^32 exhaustive sweep in-repo** for six formats (`bzt-ec1 exhaustive`,
      `results/exhaustive.csv`, `value_lost = 0`)
- [x] Python/C parity over 40,000 cases, skipped with a stated reason when the library is absent
- [x] CI runs the tests on Python 3.11 and 3.13 without numpy, plus a benchmark smoke job
- [x] no silent `xfail`: no test is expected to fail
- [x] CI runs the exhaustive sweep? — no: too slow for every push. It is a manual gate,
      recorded in `results/exhaustive.csv` with a commit hash
- [ ] coverage report in CI
- [ ] static analysis (mypy/ruff) in CI
- [ ] sanitizer build of the C path

## Known limitations and security

- [x] `docs/KNOWN_LIMITATIONS.md` (28 items)
- [x] `docs/SECURITY_AND_ROBUSTNESS.md`, including the one known exposure (reference Gorilla
      decoder does not bound-check a truncated bitstream)

## Selector safety

- [x] the selector falls back to binary32 when a requirement cannot be met, and lists the
      violations (`tests/test_selector.py`)
- [x] every decision carries the measurements it was based on

## Traceability

- [x] every number in `docs/RESULTS_SUMMARY.md` maps to a CSV row and a commit
- [x] every experiment record carries `git_commit`, `dirty_tree`, environment and metrics
- [ ] a published paper draft — not written; `docs/RESULTS_SUMMARY.md` is the raw material

## Release mechanics

- [x] version `0.2.0`, `CHANGELOG.md` entry
- [x] MIT licence (`LICENSE`)
- [x] install instructions (`README.md`, `pip install -e .`)
- [ ] git tag and GitHub release — **not created**; the brief requires explicit permission for
      tags and releases
- [ ] independent external review

## Gate before calling this production-ready

Not met, and deliberately not claimed:

1. no cross-machine benchmark;
2. no state-of-the-art baseline for compression or ML quantization;
3. ~~no exhaustive sweep inside this repository~~ — **closed in v0.3.0**;
4. no energy measurement;
5. no external review.

Until all five are done, the honest label is **research preview**, which is what `README.md` and
`pyproject.toml` say.
