# Phase 1 closeout — the four P0 fixes, verified on merged `main`

Every number below was produced **after** the merge, with the branch deleted from the remote and the
local clone pulled to `main`. Command, repository and total are all stated, because a phase is not
closed by a PR being merged — it is closed by the merged tree passing the checks that the phase
created.

## Merged commits

| repository | squashed commit | PR | what it changed |
|---|---|---|---|
| `Bekzodjon-Teoriyasi` | `093a1d2a` | #4 | `CodecError` for NaN/∞; `mathcheck` gate; CI stops printing its own verdict; `bztp` extreme-range rule stated |
| `BZT-CE32-bit21-bit24` | `319c27ec` | #2 | F-A16 format-aware accumulator; F-A15 parity binary actually run; `requirements-test.txt` |
| `Bekzodjon-BZT-X-QDI` | `9acb9f98` | #5 | WP-24 retired in place; `CLAIMS.md`; `scripts/check_retired_claims.py` gate |
| `BZT-EC1` (this repo) | `dec7d33e` | #29 | Phase 0 audit bundle + ADR 0001 + CHANGELOG 0.21.0 |

No repository lost a file: every change is additive or an in-place strike/annotation.

## Post-merge verification

| repository | command | before | after |
|---|---|---|---|
| `Bekzodjon-Teoriyasi` | `pytest glyph bztp/tests bztx/tests bench codecs -q` | 160 passed | **184 passed** |
| `Bekzodjon-Teoriyasi` | `python -m bztx.mathcheck` | 9 PASS / **1 FAIL** (M6) / 3 CONDITIONAL | **10 PASS / 0 FAIL / 3 CONDITIONAL** |
| `Bekzodjon-Teoriyasi` | `python -m bztx.run_all --quick` | rc=0 **with M6 FAIL inside** | rc=0, no FAIL inside (the gate exists now) |
| `Bekzodjon-BZT-X-QDI` | `pytest experiments` | 312 passed, 12 skipped | **312 passed, 12 skipped** (unchanged — docs only) |
| `Bekzodjon-BZT-X-QDI` | `python scripts/check_retired_claims.py` | — | **clean (50 documents)** |
| `BZT-CE32-bit21-bit24` | `BZT_REQUIRE_NATIVE=1 pytest tests -q` | 366 passed, **1 failed**, 2 xfailed | **373 passed** (0 failed, 0 xfailed) |
| `BZT-EC1` | `pytest tests -q` | 507 passed, 1 skipped | **507 passed, 1 skipped** |
| `BZT-EC1` | `python tools/spec_gen.py --check` | fresh | **fresh** |

Environment: `Python 3.13.15` (GCC 14.2.0), `pytest 9.2.0`, `numpy 2.6.0`, Linux x86-64, 4 cores.
CE32 additionally `make -C csrc` with `gcc -O2 -std=c11 -ffp-contract=off`.

## What the fixes actually establish

1. **A silent wrong answer is gone, and the API that allowed it is gone with it.** CE32's
   `dot_exact_codes` no longer has a "guess the layout" overload; `ExactAccum` refuses code input
   without a format. That is a breaking change on purpose: the old signature *was* the defect.
2. **A gate that could not fail now can.** The theory repository's `M6 FAIL` had shipped green for
   the life of the step, because the CI step printed the verdict instead of exiting with it.
   `test_verdict_gate.py` asserts the non-zero exit on a synthetic FAIL, so the gate cannot silently
   regress to a print.
3. **A retraction is now structural.** QDI withdrew its 5.25-bit headline in one place and kept
   selling it in another; a regex gate now fails the build when a retired phrase appears without its
   marker. The register (`CLAIMS.md`) gives each claim an id, so prose can cite `C-Q03` instead of
   paraphrasing it.
4. **The C↔Python parity claim has a live gate.** CE32 built `selftest_v14` and never ran it; the
   Python-side parity test used `PATH`'s interpreter and failed for an unrelated reason in a clean
   venv. Both are fixed, and CI now runs 263,886 vectors through the C encoder and decoder.

## What Phase 1 did **not** establish

- **No accuracy, speed or memory number was verified.** Every CSV under `results/` remains
  `verification_status: reported-unverified` until Phase 5 regenerates it in a pinned environment
  (B-19, B-20).
- **No novelty claim.** `docs/baseline/PRIOR_ART_PLAN.md` is a plan, not a search; the novelty gate
  stays closed until Phase 2 executes it.
- **9 CE32 defects remain open** (F-A7, F-A8, F-A13, F-A14, F-A17, F-A18, F-A20, F-A21) — listed with
  severity and owner phase in that repository's `AUDIT.md`. The highest-value one is **F-A13**: the
  exhaustive driver cannot sweep the *shipped* format, so the 2³² evidence covers only the
  predecessors.
