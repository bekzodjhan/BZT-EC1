# Phase 0 — baseline audit

**Date** 2026-12-31 · **Auditor** OpenHands agent (AI), on behalf of Xudoyberdiyev Bekzodjon Xamroqul o'g'li
**Scope** the three repositories named by the master specification, plus BZT-EC1 as the integration target
**Rule applied** nothing in this document is asserted without a command, a file path, or a test run that
produced it. No repository was modified outside this branch, and nothing was pushed.

---

## 1. What was audited

| repo | commit | role per the master spec |
|---|---|---|
| `bekzodjhan/Bekzodjon-Teoriyasi` | `5e75ae9` (main) | theory, theorem index, BZT-R, BZT-P, BZT-2L, experiments |
| `bekzodjhan/Bekzodjon-BZT-X-QDI` | `fb648e1` (main) | QDI, micro-float, BFP, bit allocation, KV-cache |
| `bekzodjhan/BZT-CE32-bit21-bit24` | `4c8f8d4` (main) | A21H formats, registry, exact arithmetic, C/Python parity |
| `bekzodjhan/BZT-EC1` | `6ff6528` (main) | integration target (not in the spec's list, but it is the descendant of CE32 v1.4) |

`docs/baseline/REPOSITORY_INVENTORY.csv` carries branches, tags, file counts, licences, CI shape and
measured test totals per repo.

### 1.1 A fact that changes the plan

BZT-EC1 is **not a fourth independent effort**: it is the port of `BZT-CE32-bit21-bit24` v1.4.0. Its
`AGENTS.md` cites `4c8f8d4`, which is exactly the audited head of the CE32 repository. So the "three
repositories" are really **two code bases** (CE32 → EC1 lineage) plus two research programmes
(Teoriyasi, QDI). Consequences:

- A fix applied only in EC1 does **not** fix CE32, and CE32 is the repository the master prompt names.
  This audit found exactly that asymmetry (§3, P0-1).
- Phase 2 (one machine-readable spec) must decide which of the two A21H code bases is normative:
  EC1 has `spec/` + a generator + a CI freshness gate, CE32 does not. The recommendation is EC1, with
  CE32 converted to a thin pointer plus its exhaustive artifacts (§7).

## 2. Environment of every measurement

```
Linux x86_64, 4 cores (AMD EPYC 9B14), python 3.13.15
BZT-CE32 / BZT-EC1 : pytest 9.2.0, numpy 2.6.0   (fresh venv `/workspace/project/.venv-baseline`)
Teoriyasi          : fresh venv, pinned `requirements.txt` (numpy 2.5.5, zfpy 1.0.1.post0,
                     zstandard 0.26.0, brotli 1.2.1, sgp4 2.27, numcodecs 0.18.0, matplotlib 3.11.2)
BZT-X-QDI          : fresh venv, `requirements.txt` (numpy, matplotlib, reportlab, pytest, z3-solver)
```

The sandbox had **no** Python packages when this audit started (site-packages held only `pip`), so every
suite below was installed and run from scratch. That is a reproducibility finding in its own right:
see `TEST_BASELINE.md` §4.

## 3. Critical findings

Full register: `CRITICAL_ISSUES.md`. The three that matter most:

### P0-1 · A21H exact accumulation returns a silent wrong answer (reproduced)

The master spec (§7.1) names this bug. It is real, it is in **BZT-CE32-bit21-bit24**, and it is silent:

```python
from bzt_ce32.codecs import FORMATS
from bzt_ce32.arithmetic import ExactAccum
fmt = FORMATS['a21h14']; c = fmt.encode_frac(1.5)      # 0x2FF00000
acc = ExactAccum(); acc.add_code_product(c, c)
acc.exact            # -> 225/1180591620717411303424 = 1.906e-19
fmt.decode_frac(c) ** 2   # -> 9/4 = 2.25
```

`dot_exact_codes` reads sign/exponent/fraction at IEEE binary32 offsets, so an A21H code is
reinterpreted. Error: **19 orders of magnitude**, no exception. CE32's `AUDIT.md` records it as
`F-A16` and pins it with two `xfail` tests — honest, but pinned, not fixed.

**BZT-EC1 has already fixed it** (`modules/compute/exact.py` routes every code through `dyadic()`,
regression `tests/test_regression_fa16.py` passes). The fix was never back-ported. Fixing CE32 is the
first correctness task of Phase 1, and it is a candidate for "deprecate CE32 in favour of EC1" instead
of maintaining two code bases (§7).

### P0-2 · The BZT-R ring encoder does not handle NaN or infinity (theory repo, its own check says FAIL)

`bztx/mathcheck.py` check `M6` — *"the encoder handles NaN and infinity"* — verdict **FAIL**:
`ring.encode(nan/inf/-inf)` leaks `ValueError`/`OverflowError` instead of a typed codec error or a
NaR code. Measured on `bztx/results/mathcheck.json`:

```
13 checks: 9 PASS, 3 CONDITIONAL (M4, M5, M7), 1 FAIL (M6)
```

### P0-3 · CI does not gate on its own failing check (theory repo)

`.github/workflows/ci.yml` runs `bztx.run_all --quick` and then **prints** the FAIL ids — the step
cannot fail because the exit status of the print is what GitHub sees. A repository whose own
verification says `M6 FAIL` ships green. This is the single most dangerous pattern found today: the
gate exists, reports honestly, and is not wired to the build.

### Ranked list (short form)

| rank | id | repo | severity | one line |
|---|---|---|---|---|
| 1 | P0-1 | CE32 | critical | exact accumulation silently misreads A21H codes (2.25 → 1.906e-19) |
| 2 | P0-2 | Teoriyasi | high | ring encoder raises on NaN/Inf (its own M6 check FAILs) |
| 3 | P0-3 | Teoriyasi | high | CI prints FAIL ids without failing the build |
| 4 | P1-1 | CE32 | high | C↔Python parity test shells out to bare `python3`; measured **1 failed** in a clean venv; CI never builds `selftest_v14` (F-A15) |
| 5 | P1-2 | QDI | high | the 5.25-bit product claim is withdrawn in §v0.30 but still headlined 20 lines later (§v0.29) |
| 6 | P1-3 | all | high | two A21H code bases + three claim sets, no single normative spec |
| 7 | P2-1 | CE32/EC1 | medium | documented test totals do not reproduce (CE32 claims 367 passed; measured 366 + 1 failed) |
| 8 | P2-2 | CE32 | medium | "32× better" is absolute error in `[1,128)`; relative error is 4× worse outside `[8,128)` |
| 9 | P2-3 | all | low | GitHub reports licence `NOASSERTION` although each repo ships MIT text |
| 10 | P2-4 | all | medium | the only spec-derived decoder is EC1's (Python, decode-only, A21H family); there is no independent implementation in a second language and none for the Z family |

## 4. What is genuinely strong (evidence, not praise)

These are the assets the roadmap should build on rather than rewrite:

1. **EC1's gate discipline.** `ci.yml` builds the C library, runs an ASan/UBSan fuzz pass (200,000
   codes), checks that `spec/` is fresh (`tools/spec_gen.py --check`), and runs the tests with
   `BZT_REQUIRE_NATIVE=1` so a missing native library is a failure, not a skip. That is the model the
   other repositories are missing.
2. **CE32's exhaustive artifacts.** 2^32 codes decoded per format with `value_lost` counters, 263,886
   C↔Python encode vectors, 100,000-code ordering check, 17,498 pairs that binary64 cannot separate.
   The claim "the codec is complete and order-correct" is *supported*.
3. **Honest self-correction already in the tree.** Theory's `GAPS.md` G17/G18 **lower** the published
   advantage (SZ3 gap 14× → 3.1×; Parker 3.3× → 1.05×; Moon 0.01 % loses). QDI's v0.30 withdraws its
   own headline. EC1's `KNOWN_LIMITATIONS.md` lists 30 limitations including "no independent review".
   This is rare and it is the reason the remaining defects are findable at all.
4. **A machine-checked proof exists and runs**: QDI `proofs/round_bound.py` (z3) — flat bound `sat`,
   counter-example without integrality `n=12337/2`, taper family `unsat`, a deliberately false claim
   `sat` as a control. `PROOF OK`, and CI runs it.

## 5. What is not established (and must not be claimed)

| claim | status after this audit |
|---|---|
| C-001 "A21H covers all 2^32 codes" | **supported in CE32** (its own sweep), **not re-run here**; needs an independent artifact check (Phase 5) |
| C-002 "A21H is 32× more precise" | **domain-limited**: absolute error in the zone; 4× worse relative outside `[8,128)`; 7–27× worse on matmul/MLP |
| C-003 "BZT-P max error ≤ tolerance" | **empirical only** in this tree; no formal proof file found for `h = 2·eb·(1−2^-20)` under stated assumptions |
| C-004 "BZT-P compresses 10×" | dataset-specific, and one published ratio was itself corrected downward (G17/G18) |
| C-005 "QDI KV-cache saves memory" | **withdrawn** for 5.25 bits; current best is *parity* with int8 at ~8.1 bits; real LLM KV-cache test still "planned, not yet run" |
| C-006 "BZT is quantum" | **no** quantum model, no state space, no operators, no hardware evidence in any of the three repos → must be labelled conceptual analogy or removed |
| "BZT-EC1 is production ready" | not claimed by EC1 itself; release status is 0.x experimental, correctly |

## 6. Per-repository state

### 6.1 BZT-CE32-bit21-bit24 (`4c8f8d4`)

- 130 files, 56 Python, 20 Markdown, 14 C sources, 18 commits, **no tags**, no `pyproject.toml`.
- `AUDIT.md` is a strong document: F-A1…F-A21, each with severity, reproducer and fix. **10 open**
  (F-A7, F-A8, F-A13, F-A14, F-A15, F-A16, F-A17, F-A18, F-A20, F-A21).
- Measured: `366 passed, 1 failed, 2 xfailed`. The failure is the C↔Python parity test, failing
  because it invokes `python3` from `PATH` instead of `sys.executable`
  (`tests/test_v14_parity.py:37`) and the system interpreter has no numpy. On a machine where
  `/usr/local/bin/python3` *is* the test interpreter, the same test passes — the gate is
  environment-dependent, which is why `AUDIT.md` could record "367 passed" in good faith.
- `import bzt_ce32` hard-requires numpy (F-A14), so the "pure Python reference" is not pure.

### 6.2 Bekzodjon-Teoriyasi (`5e75ae9`)

- 400 files, 109 Python, 101 Markdown, 57 commits, tags `v2.0/v5.0/v6.0`, 16-language READMEs.
- `verify.sh` + `bztx.run_all --quick` run **6 stages**; all return 0.
- `mathcheck`: 9 PASS / 3 CONDITIONAL / 1 FAIL (M6). CONDITIONAL are honest scope limits
  (M4 nucleus size, M5 1e-15-below-integer, M7 the 49-bit code length is only true for |n| < 2^24).
- `GAPS.md` G1–G18 with 5 still open: G6 (timings mixed into result JSONs), G8 (mixed-language docs),
  G9 (`tools/book/*` cannot run: `cv2`/`reedsolo`/`bhk` missing), G10 (PDFs not rebuilt in CI),
  G13 (`hpc/` C++ kernel has no fuzz).
- Test baseline: `160 passed` across `glyph`, `bztp/tests`, `bztx/tests`, `bench`, `codecs`.

### 6.3 Bekzodjon-BZT-X-QDI (`fb648e1`)

- 347 files, 146 Python, 48 Markdown, tags v0.5.0…v0.12.0, CI matrix py3.10–3.12.
- `312 passed, 12 skipped` (skips = optional ZFP/zstd competitors absent, recorded honestly).
- z3 proof runs and passes; CI wires it (`python -m proofs.round_bound`).
- The withdrawn headline is handled in prose but **not in place**: `README.md:39` says WP-24's
  headline is withdrawn; `README.md:59` still sells it ("token at 5.25 bits … above int8 … with 35 %
  less memory"). Versioned documents must not contradict each other 20 lines apart.

### 6.4 BZT-EC1 (`6ff6528`, integration target)

- 319 tracked files, 167 Python, 50 Markdown, 17 C, 24 result CSVs, 49 test modules, 53 commits.
- Measured in a fresh venv: **507 passed, 1 skipped** (`zfpy` not installed). An earlier sandbox state
  with `zfpy` present gave 504 passed / 2 skipped, so the totals are environment-dependent by exactly
  the optional-dependency set — recorded in `TEST_BASELINE.md`, not hidden.
- Has: `spec/` + generator + freshness gate, `CLAIMS_LEDGER.md` (C1–C83), `KNOWN_LIMITATIONS.md`
  (30 items), `KNOWN_ISSUES.md` (F-EC1-xx), `AUDIT*.md`, `PRIOR_ART_REVIEW.md` (explicitly "not
  performed"), C arithmetic with bit-for-bit parity (68 tests), fma defined and measured.
- Has more than the other three: `modules/numeric/independent.py` is a decoder transcribed from
  `docs/FORMAT_SPEC.md` that imports nothing from the engine, and it has already found three spec
  defects (a field width stated as 5 bits when it is 7; one-class-bit formats with no normative
  section; `n = 0` ring divergence). It is decode-only, in the same language, and covers the A21H
  family.
- Lacks: independent implementation in a second language (Kotlin/C++), independent *arithmetic*,
  formal proof dossier, real-model ML experiment, novelty matrix.

## 7. Structural recommendation (needs approval before execution)

The master spec says "do not merge the three repositories immediately; first baseline + cleanup per
repo, then an ADR". This audit supports a sharper version of that:

1. **EC1 becomes the normative code base** (it is the CE32 lineage with gates, spec generation and the
   F-A16 fix already in).
2. **CE32 becomes an artifact repository**: keep its 2^32 sweeps, its C sources and `AUDIT.md` history;
   stop maintaining a second Python reference. No files are deleted — a `SUPERSEDED.md` pointer plus
   archived tags.
3. **Teoriyasi stays the theory repository** (it has the honest gap register and the theorem index) and
   must gain the CI gate that fails on `mathcheck` FAIL.
4. **QDI stays an experiment repository** with a claims register in which WP-24 is marked superseded in
   place.
5. One ADR records this, one monorepo decision follows *after* Phase 2 (spec), not before.

## 8. Reproducibility of this audit

```bash
# BZT-CE32-bit21-bit24
git clone https://github.com/bekzodjhan/BZT-CE32-bit21-bit24 && cd BZT-CE32-bit21-bit24
python3 -m venv .venv && .venv/bin/pip install pytest numpy
.venv/bin/python -m pytest tests -q        # 366 passed, 1 failed, 2 xfailed  (see TEST_BASELINE.md §2)

# Bekzodjon-Teoriyasi
git clone https://github.com/bekzodjhan/Bekzodjon-Teoriyasi && cd Bekzodjon-Teoriyasi
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest glyph bztp/tests bztx/tests bench codecs -q      # 160 passed
.venv/bin/python -m bztx.run_all --quick && .venv/bin/python -c \
  "import json;d=json.load(open('bztx/results/mathcheck.json'));print([r['id'] for r in d if r['verdict']!='PASS'])"

# Bekzodjon-BZT-X-QDI
git clone https://github.com/bekzodjhan/Bekzodjon-BZT-X-QDI && cd Bekzodjon-BZT-X-QDI
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest experiments -q  # 312 passed, 12 skipped
.venv/bin/python proofs/round_bound.py     # PROOF OK
```

## 9. Deliverables of Phase 0

| file | content |
|---|---|
| `docs/baseline/BASELINE_AUDIT.md` | this document |
| `docs/baseline/REPOSITORY_INVENTORY.csv` | machine-readable inventory |
| `docs/baseline/CLAIMS_REGISTER.md` | every audited claim → class → evidence → status |
| `docs/baseline/CRITICAL_ISSUES.md` | ranked defects with reproducer, impact, owner phase |
| `docs/baseline/TEST_BASELINE.md` | exact commands, environment, totals, and the deltas |
| `docs/baseline/PRIOR_ART_PLAN.md` | what must be searched before any novelty word |
| `docs/baseline/EXECUTION_BACKLOG.md` | phase-ordered PR queue with acceptance criteria |

## 10. What this audit did not do

- Did not re-run CE32's 2^32 sweep (hours; the artifacts exist and their checksums must be verified in
  Phase 5, not trusted because a CSV exists).
- Did not verify any benchmark number in any repository. Every CSV in `results/` is *unverified* until
  Phase 5 regenerates it in a pinned environment.
- Did not perform the prior-art search (Phase 7); no novelty claim is made or implied.
- Did not modify, delete or push anything in the three audited repositories.
