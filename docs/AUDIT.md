# P0 audit — the three source repositories

Read-only inspection. Commits pinned on 2026-12-29; nothing was pushed to any of them.

| repository | default branch | head commit | date | what it holds |
|---|---|---|---|---|
| `bekzodjhan/Bekzodjon-Teoriyasi` | `main` | `33be2594` | 2026-12-27 | `bench/`, `bztp/` (BZT-P), `bztx/` (adaptive/bitplane experiments), `codecs/`, `data/` |
| `bekzodjhan/Bekzodjon-BZT-X-QDI` | `main` | `dcba2590` | 2026-12-27 | `bztqdi/` (12 modules), `experiments/`, `proofs/`, `docs/`, `scripts/` |
| `bekzodjhan/BZT-CE32-bit21-bit24` | `main` | `4c8f8d4` | 2026-12-29 | `bzt_ce32/` (A21/A21H/P24/Q16.16/posit), `csrc/` (C reference, exhaustive sweep), `tests/`, `results/`, `docs/` |

## What was executed, and what was only read

| repository | executed here | read here |
|---|---|---|
| BZT-CE32 | its test suite and sweeps were run in that repository (367 passed, 2 xfailed; 2^32 codes x 2 formats, `value_lost = 0`); its engine was ported and re-tested here (100 tests, 12,000 parity comparisons) | all of `bzt_ce32/`, `csrc/`, `docs/`, `results/` |
| Teoriyasi | **not executed** | file inventory, module names, README/RESULTS presence |
| BZT-X-QDI | **not executed** | file inventory, module names |

Not executing the other two suites is a gap, stated here rather than hidden. Their components
are therefore **not scored** and not accepted.

## Scorecard

Scores are 0-5 and require evidence in this repository. `n/s` = not scored (no execution).

| component | source | correctness | math | benchmark | speed | integration | reproducibility | novelty | decision |
|---|---|---|---|---|---|---|---|---|---|
| A21H v1.4 numeric core | BZT-CE32 | 5 | 4 | 4 | 2 | 4 | 4 | 3 | **ACCEPT** |
| A21H N=9 variant | BZT-CE32 | 4 | 3 | n/s | n/s | 4 | 4 | 3 | EXPERIMENTAL |
| P24 / Q16.16 / posit32 baselines | BZT-CE32 | 5 | 4 | 4 | 4 | 5 | 5 | 0 | ACCEPT as baselines |
| exact accumulation | BZT-CE32 + fixed here | 5 | 5 | 4 | 3 | 5 | 5 | 2 | **ACCEPT** |
| BZT-P compression | Teoriyasi | n/s | n/s | n/s | n/s | n/s | n/s | n/s | CONDITIONAL |
| BZT-2L / `bztx` experiments | Teoriyasi | n/s | n/s | n/s | n/s | n/s | n/s | n/s | EXPERIMENTAL |
| `codecs/` (bzt30, bztl, qhcp) | Teoriyasi | n/s | n/s | n/s | n/s | n/s | n/s | n/s | ARCHIVE (superseded by A21H) |
| QDI quantization | BZT-X-QDI | n/s | n/s | n/s | n/s | n/s | n/s | n/s | EXPERIMENTAL |

Why the numeric core scores 2 on speed: 44 ns per encode against 0.92 ns for a hardware float32
cast, i.e. ~48x slower, and there is no SIMD path for v1.4. Why it scores 3 on novelty: the
idea of adaptive precision is not new; the specific class-split and its dyadic closedness are
described in `docs/RELATED_WORK.md` without a priority claim.

## Defects found in the sources (all documented, none hidden)

| id | repository | what | status |
|---|---|---|---|
| F-01 | Teoriyasi `bench/formats.py` | `posit_encode` shifted the sign out of the word for negative values | fixed upstream; the same encoder still saturates underflow (below) |
| F-A10 | BZT-CE32 `bzt_ce32/posit.py` | every underflow encoded as `maxpos` (`1e-45 -> 1.33e36`) | fixed in BZT-CE32 v1.4, carried into this port |
| F-A11 | BZT-CE32 benchmarks | a finite `float` return was counted as overflow, so posit's `+0` looked like `inf` | fixed in v1.4 |
| F-A16 | BZT-CE32 `arithmetic.py` | exact accumulation read IEEE binary32 fields, silently misreading A21H codes | **fixed here** (`tests/test_regression_fa16.py`) |
| F-A13 | BZT-CE32 `benchmarks/exhaustive.py` | asserts `noncanonical == 0`, which is false for the hybrid formats; crashes on the primary format | open there, not applicable here |
| F-A15 | BZT-CE32 CI | the C/Python parity test skips in CI because `csrc` is not built in the Python job | open there |
| F-EC1-01 | this repository | 0.4 % of A21H codes are redundant (`n = 0` ring), so `encode(decode(c)) != c` for them | documented, pinned by a test, recommended for removal in v1.5 |

## Decision for this repository

* **ACCEPT**: A21H v1.4, the exact-accumulation module, and the three baselines (needed for any
  honest comparison).
* **EXPERIMENTAL**: A21H N=9, and everything from the other two repositories until its suite runs
  here and a fair benchmark exists.
* **CONDITIONAL**: BZT-P compression — accepted only with a ZFP/SZ3/SPERR/MGARD comparison on the
  same data and error bound.
* **ARCHIVE**: the older `codecs/` variants, kept for history, not imported.
