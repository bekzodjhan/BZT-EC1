# AGENTS.md

Repository notes for AI agents working on BZT-EC1.

## What this is

A 32-bit adaptive numeric format family (`a21h14` is the flagship) with a Python reference engine, a
C core, a benchmark protocol, an experiment-record trail and a claim ledger. Every published claim
must point at a CSV in `results/`, a test in `tests/`, or a record in `experiments/records/`.

## Commands

```bash
python3 -m pytest tests -q                 # full suite (~25 s, 235 tests)
python3 -m core.cli self-test              # format self-test + native parity
python3 -m core.cli benchmark --suite all  # regenerate results/*.csv + experiment records
python3 -m core.cli benchmark --suite ring-window    # ±2 seed window proof-by-measurement
python3 -m core.cli benchmark --suite indep-encode   # spec-only encoder vs the engine
make -C csrc libbzt.so                     # native path (decode ~8 ns, encode ~45 ns)
make -C csrc sanitize && ./csrc/fuzz_asan 1000000    # ASan+UBSan fuzz
python3 -m core.cli experiment verify      # records complete and from a clean tree
```

## Invariants

- **Infinity is layout-dependent**: `inf_code = (BODY << (31 - class_bits)) | ((2^E_bits - 1) << M_bits)`.
  Never hardcode it again (F-S5 shipped `a21h14_n9` overflow as 2^512).
- **Tie-break key is `(distance, class rank, payload LSB, code)`** — nearest, then lowest class rank,
  then even payload. Tests in `tests/test_specials_layout.py`.
- **Ring search is a ±2 window around `r_of_u(u)`**; the window is *measured*, not proved
  (`results/ring_window.csv`, worst offset 1).
- **Two encoders must agree**: `modules/numeric/independent_encode.py` is written from the spec and
  shares no constants with the engine. Any change to the engine must keep it in agreement.
- Money-style exactness comes from `Fraction`; the C path takes a `double` and cannot round-trip
  ~1–3 % of codes (documented in `docs/KNOWN_LIMITATIONS.md`).

## Conventions

- Numeric claims need a row in `docs/CLAIMS_LEDGER.md` with a status
  (`reproduced` / `rejected` / `inconclusive` / `open`) and the file that decides it.
- Results are generated, never hand-edited: `bzt-ec1 reproduce-report` then the suites.
- Benchmarks must state the machine (`results/environment.txt`) and the repeat count.
- Do not claim a baseline you could not run. SZ3/MGARD/SPERR are absent with a recorded reason.
- Archive, don't delete: superseded generations stay under `archive/`.

## P1 audit state (v0.9.1)

- The encoder is checked by `modules/numeric/independent_encode.py` (bisection on the exact
  decode, spec-only). Keep it independent: no seed, no ring window, no shared constants — that is
  how F-S5 (layout-hardcoded infinity) and F-S6 (tie-break) were found.
- `canon_inf` is a function of the layout (`inf_code(layout)`); never hardcode `0x7F800000`-style
  constants in an encoder or in `csrc/`.
- The ±2 window is measured (`benchmarks/ring_window.py`, 23.6M Voronoi interiors), not proved.
  `tests/test_ring_window.py` must pass `out=` so it cannot overwrite the published scan.
- `benchmarks/zone_split.py` prices the A22/A23 trade-off (zone width vs ring resolution).
- `tests/test_p24_ieee.py` pins P24 to `struct.pack("<f")`: 40k cases, 0 mismatches.
- Numbers live in `results/*.csv`; every claim in `docs/` names its CSV and status.

## Session environment notes

- A restarted sandbox loses the dev Python packages (`pytest`, `numpy`) and `gh` auth. Before
  trusting a test count, run `pip install -q pytest numpy` and `GH_TOKEN=$GITHUB_TOKEN gh ...`.
  A missing `numpy` turns `tests/test_ml_task.py` into a *skip*, which looks green.
- `make -C csrc check` (selftest) and `make -C csrc sanitize` take minutes; run them in the
  background and poll the log rather than in the foreground.
- `csrc/libbzt.so` and `csrc/selftest` are tracked binaries: rebuilding them dirties the tree, so
  commit them together with the C change they came from.
