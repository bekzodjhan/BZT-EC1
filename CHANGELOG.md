# Changelog

## 0.1.0 - 2026-12-29

First working ecosystem. Nothing is claimed beyond what `results/` and `tests/` contain.

### Added

- `core/`: the `Format` contract (encode / decode / validate / capabilities), a registry with
  declared-but-unavailable entries, exact error metrics, and the `bzt-ec1` CLI
  (`list-modules`, `inspect-format`, `encode`, `decode`, `self-test`, `test`, `benchmark`,
  `reproduce-report`).
- `modules/numeric/`: `a21h14` (BZT-A21H v1.4, ACCEPT), `a21h14_n9` (experimental), and the
  baselines `p24` (IEEE binary32, exact), `q1616`, `posit32` (es = 2). The engine is ported
  from BZT-CE32-bit21-bit24 v1.4.0 (commit `4c8f8d4`).
- `modules/compute/`: `ExactSum` (integer bins per exponent), `dot_codes`, `dot_values`,
  correctly rounded `add_codes` / `mul_codes` for every dyadic format.
- `modules/compression/`, `modules/ai/`: catalogue entries with reasons, no code.
- `benchmarks/`: seeded datasets, environment capture, 5-run timing with median/IQR, accuracy
  and speed suites, and a report builder that writes `results/REPORT.md` from a fresh run.
- `tests/`: 100 tests across unit, property, exhaustive-sample, fuzz, parity, regression,
  edge cases and CLI.

### Fixed

- Exact accumulation no longer reads IEEE binary32 fields for A21H codes (inherited defect
  F-A16 from BZT-CE32 v1.3): values go through `dyadic()`, so hull-ring codes with `g >= 6`
  accumulate exactly. Regression test: `tests/test_regression_fa16.py`.

### Documented, not fixed

- 0.4 % of A21H codes (ring class with `n = 0`) are redundant: BODY represents their values at
  least as well, and `encode` always prefers BODY. See `docs/KNOWN_ISSUES.md` F-EC1-01.
