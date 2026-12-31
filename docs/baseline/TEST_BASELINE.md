# Test baseline — what runs, where, and what it actually printed

Every number below was produced in this audit, on this machine, with the command shown. Where a
repository's own documentation states a different number, the delta is explained rather than smoothed.

## 1. Environment

```
host     Linux x86_64, 4 cores, AMD EPYC 9B14
python   3.13.15 (CPython)
venvs    /workspace/project/.venv-baseline  pytest 9.2.0, numpy 2.6.0
         /tmp/base_theory/.venv             pinned requirements.txt (numpy 2.5.5, zfpy 1.0.1.post0,
                                            zstandard 0.26.0, brotli 1.2.1, sgp4 2.27,
                                            numcodecs 0.18.0, matplotlib 3.11.2, pytest 9.2.0)
         /tmp/base_qdi/.venv                requirements.txt (numpy, matplotlib, reportlab,
                                            pytest, z3-solver)
```

The sandbox began with **no** third-party packages (`site-packages` held only `pip`). Every suite was
therefore installed and run from scratch, which is the "clean environment" the master spec asks for —
and which immediately exposed one environment-dependent test (§2).

## 2. BZT-CE32-bit21-bit24 @ `4c8f8d4`

```
$ .venv/bin/python -m pytest tests -q
1 failed, 366 passed, 2 xfailed, 1 warning in 34.69s
```

| item | value |
|---|---|
| documented in `AUDIT.md` | "367 passed, 2 xfailed" |
| measured | 366 passed, **1 failed**, 2 xfailed |

**The failure**

```
tests/test_v14_parity.py::test_c_encoder_and_decoder_match_python
  subprocess.CalledProcessError: Command '['python3', '.../csrc/gen_vectors_v14.py']'
  returned non-zero exit status 1
```

Root cause: `tests/test_v14_parity.py:37` invokes `python3` **from `PATH`** instead of
`sys.executable`, so the vector generator runs under the system interpreter, which has no numpy
(`ModuleNotFoundError: No module named 'numpy'`, from `bzt_ce32/codecs.py:8`). On the author's machine
the system interpreter *is* the test interpreter, so the same commit reported 367 passed.

Consequences, both material:

1. The C↔Python parity claim (N-03) is gated by a test that **passes or fails depending on which
   interpreter `PATH` resolves**. It is not a gate.
2. `AUDIT.md` F-A15 says the parity test "**skips** in CI". Measured here it **fails**, so F-A15's
   description of the failure mode is itself inaccurate.

The two `xfailed` tests are both `F-A16` (exact accumulation reading binary32 fields) — the P0 silent
wrong answer reproduced in `BASELINE_AUDIT.md` §3.

## 3. Bekzodjon-Teoriyasi @ `5e75ae9`

```
$ .venv/bin/python -m pytest glyph bztp/tests bztx/tests bench codecs -q
160 passed, 2 warnings in 4.84s

$ .venv/bin/python -m bztx.run_all --quick
bztx.audit             rc=0    0.7s
bztx.mathcheck         rc=0    0.3s
bztx.thresholds        rc=0    0.2s
bztx.countertests      rc=0    9.8s
bztx.security          rc=0    0.2s
bztx.rejected          rc=0    1.5s
```

All six stages exit 0, and yet:

```
$ python3 -c "import json;d=json.load(open('bztx/results/mathcheck.json')); ..."
13 checks: 9 PASS, 3 CONDITIONAL, 1 FAIL
non-PASS ids: M4 (CONDITIONAL), M5 (CONDITIONAL), M6 (FAIL), M7 (CONDITIONAL)
```

**This is the most important line in this document.** The verification stage runs, records a FAIL, and
returns 0; CI therefore goes green on a repository whose own check says the encoder mishandles NaN and
infinity. A gate that cannot fail is a report, not a gate.

`2 warnings` are real and benign-looking but worth noting: `bztp/codec.py:139` computes
`tol * (finite.max() - finite.min())` on an empty block, producing
`RuntimeWarning: invalid value encountered in scalar multiply` — that is the empty-block edge case the
master spec §4.1 asks to be specified.

## 4. Bekzodjon-BZT-X-QDI @ `fb648e1`

```
$ .venv/bin/python -m pytest experiments -q
312 passed, 12 skipped in 22.04s

$ .venv/bin/python proofs/round_bound.py
  flat round bound (n real)            sat
  counter-example without integrality  n=12337/2, y=12337/2, c=6169
  taper family                         unsat
  false claim (must be sat)            sat
PROOF OK
```

The 12 skips are the optional ZFP/zstd competitors (recorded as skipped, not as wins — the honest
choice). The z3 proof runs in CI (`python -m proofs.round_bound`). The proof's own control case (a
deliberately false claim comes back `sat`) is present, which is the check that distinguishes a
proof harness from a decoration.

## 5. BZT-EC1 @ `6ff6528` (integration target)

```
$ .venv-baseline/bin/python -m pytest tests -q
507 passed, 1 skipped in 186.30s
SKIPPED [1] tests/test_zfp_baseline.py:9: zfpy is not installed
```

An earlier sandbox state (before the package reset, with `zfpy` present) gave **504 passed, 2 skipped**
on the same commit. The delta is exactly the optional-dependency set, and it is recorded here rather
than averaged away. `zfpy` in this environment flips the ZFP-baseline test from "runs" to "skipped":
worth one investigation in Phase 5, because a comparison suite that silently skips its baseline is the
AUD-010 failure mode again.

`BZT_REQUIRE_NATIVE=1` is set in EC1's CI so a missing `libbzt.so` is a failure, not a skip; this audit
ran without that variable and the native tests still executed (the library was built).

## 6. What no repository tests today

| gap | who has it |
|---|---|
| fuzz on the bitstream parser (truncation, bit flips, length overflow) | none; Teoriyasi `hpc/` has no fuzz (G13) |
| tie-break tests for the ±2 candidate window (F-A20) | none; the spec calls the search optimal without proof |
| NaN/Inf through the ring encoder | Teoriyasi — and its own check FAILs (M6) |
| C↔Python parity in CI for CE32 | none (F-A15); the pytest test is environment-dependent (§2) |
| import without numpy | EC1 (CI step) — CE32 fails it by design (F-A14) |
| deterministic output on identical input/spec/version | none of the four |
| benchmark re-run in a pinned environment | none; every `results/` CSV is unverified until Phase 5 |

## 7. Command index

```bash
# CE32
python3 -m venv .venv && .venv/bin/pip install pytest numpy && .venv/bin/python -m pytest tests -q

# Teoriyasi
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest glyph bztp/tests bztx/tests bench codecs -q
.venv/bin/python -m bztx.run_all --quick
.venv/bin/python -c "import json;d=json.load(open('bztx/results/mathcheck.json'));print([(r['id'],r['verdict']) for r in d if r['verdict']!='PASS'])"

# QDI
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
.venv/bin/python -m pytest experiments -q && .venv/bin/python proofs/round_bound.py

# EC1
python3 -m venv .venv && .venv/bin/pip install pytest
make -C csrc libbzt.so && BZT_REQUIRE_NATIVE=1 .venv/bin/python -m pytest tests -q
```
