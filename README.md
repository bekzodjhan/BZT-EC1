# BZT-EC1

A small, verified numeric ecosystem: one interface, one registry, one test suite, one benchmark
protocol — and no claim that is not backed by a number in `results/`.

The working name is **BZT-EC1** (the owner has not confirmed the final name). The flagship
format is **BZT-A21H v1.4**, an adaptive 32-bit format that spends two class bits to keep the
integer part of a value exact inside `[1,128)`, which makes it 32× more accurate than IEEE
binary32 there and up to 257× closer to an integer. It is **worse** than binary32 outside that
zone, and this repository says so in every table.

## Status — v0.1.0

| module | item | status | evidence |
|---|---|---|---|
| numeric | `a21h14` (BZT-A21H v1.4) | **ACCEPT** | `tests/`, `results/accuracy.csv` |
| numeric | `a21h14_n9` (E=10, M=19) | EXPERIMENTAL | registered, tested, not benchmarked |
| numeric | `p24` (IEEE binary32) | baseline / oracle | exact encode and decode from `Fraction` |
| numeric | `q1616` (fixed point) | baseline | overflow raises, no wraparound |
| numeric | `posit32` (es = 2) | baseline | validated against published posit vectors |
| compute | exact sum, dot, correctly rounded add/mul | **ACCEPT** | `tests/test_compute_exact.py` |
| compression | `bzt-p`, `bzt-2l` | **unavailable** | needs a fair ZFP/SZ3 comparison first |
| ai | `qdi`, `kv-cache` | **unavailable** | needs a real model, task metric and INT8/FP16 baselines |

Unavailable modules are *declared*: `bzt-ec1 list-modules` shows them with the reason, and
`get("bzt-p")` raises `ModuleUnavailable` instead of failing somewhere later.

## Quick start

```bash
git clone https://github.com/bekzodjhan/BZT-EC1.git && cd BZT-EC1
python3 -m pip install -e ".[test]"     # or just: python3 -m pytest tests -q

bzt-ec1 list-modules
bzt-ec1 self-test
bzt-ec1 inspect-format a21h14
bzt-ec1 encode a21h14 1.0000001          # -> 0x0049AD7F
bzt-ec1 decode a21h14 0x49ad7f           # -> 1.000000099999852 (exact fraction)
bzt-ec1 test --all
bzt-ec1 benchmark --suite all            # writes results/*.csv
bzt-ec1 reproduce-report                 # rebuilds results/REPORT.md from a fresh run
python3 examples/price_ledger.py         # 10,000-trade ledger in three formats
```

As a library:

```python
import modules                      # registers every format
from core import get
from modules.compute import ExactSum

a21h = get("a21h14")
code = a21h.encode("1.0000001")     # 4828543
value = a21h.decode(code)           # Fraction(1099511737727, 1099511627776) — exact

acc = ExactSum()                    # exact dot product, no rounding at all
acc.add_product_codes(a21h, code, a21h.encode("2"))
print(float(acc.value))
```

## The one result that matters

Same 32 bits, same inputs, exact rational reference (`results/accuracy.csv`):

| dataset | p24 (binary32) | **a21h14** | q1616 | posit32 |
|---|---|---|---|---|
| uniform in `[-1,1]`, max abs | 2.96e-08 | 1.19e-07 (**4× worse**) | 7.62e-06 | 1.86e-09 |
| uniform in `[-128,128]`, max abs | 3.81e-06 | **1.19e-07 (32× better)** | 7.62e-06 | 4.76e-07 |
| near-integer, median abs | 9.92e-07 | **2.74e-09 (362× better)** | 4.00e-06 | 1.27e-07 |
| market cents, median abs | 9.72e-07 | **6.13e-08 (16× better)** | 3.76e-06 | 1.14e-07 |
| Python encode (ns/value) | 7.5e+03 | 1.56e+05 | **1.68e+03** | 1.27e+04 |

A21H is a **zone format**: absolute quantization inside `[1,128)`, binary32-like relative
precision outside. Use it for prices and ledgers in that range, not as a general float.

End-to-end, `examples/price_ledger.py` sums 10,000 trades and compares the notional against the
exact rational total: **A21H 6.996e-05, binary32 6.172e-04, Q16.16 4.193e-04** — A21H is 8.8×
closer, because every price sits inside the zone.

## What is verified

* **All 100 tests pass** (`bzt-ec1 test --all`): unit, property, exhaustive-sample, fuzz,
  cross-implementation parity, regression, numerical edge cases, CLI.
* **Exact arithmetic by construction**: every finite value is `p·2^-k`, so sums and dot
  products are computed with integer bins and rounded once (`modules/compute/exact.py`).
* **The full 2^32 sweep is not here** — it lives in BZT-CE32 (`csrc/exhaustive`, stride 1):
  `value_lost = 0`, counters summing to exactly 2^32. This repository samples 200,000 codes
  per format and asserts the invariants that sweep established.
* **A real defect from the source project is fixed and pinned**: exact accumulation used to
  read IEEE binary32 fields and silently returned a wrong rational for A21H codes
  (`0x004B0001 × 1.0 → 6.89e-39`). See `docs/KNOWN_ISSUES.md` (F-A16) and
  `tests/test_regression_fa16.py`.

## What this is not

* Not a general replacement for float32: relative error is 4× worse outside `[8,128)`.
* Not fast: the Python reference encodes in 156 µs; the C implementation of the same
  algorithm in BZT-CE32 v1.4 does it in 44 ns. No optimized kernel ships here yet.
* Not a neural-network format: measured 7–27× worse than binary32 on matmul/MLP.
* Not a compressor and not a quantizer: those modules are declared, not implemented.

## Documentation

| file | content |
|---|---|
| [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) | components, data flow, API, dependencies |
| [`docs/FORMAT_SPEC.md`](docs/FORMAT_SPEC.md) | bit layout of all five formats, specials, examples |
| [`docs/ALGORITHMS.md`](docs/ALGORITHMS.md) | encode/decode pseudocode, exact accumulator, complexity |
| [`docs/PROOFS.md`](docs/PROOFS.md) | what is proven, what is empirical, what is conjecture |
| [`docs/EXPERIMENT_PROTOCOL.md`](docs/EXPERIMENT_PROTOCOL.md) | benchmark protocol, datasets, hardware, baselines |
| [`docs/RESULTS.md`](docs/RESULTS.md) | measured results and interpretation |
| [`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md) | every open defect, its impact and reproduction |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | architecture decisions and why |
| [`docs/RESEARCH_LOG.md`](docs/RESEARCH_LOG.md) | session-by-session log with commands |
| [`docs/RELATED_WORK.md`](docs/RELATED_WORK.md) | prior art and the honest novelty claim |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | P0–P8 phases and exit criteria |
| [`docs/AUDIT.md`](docs/AUDIT.md) | the P0 audit of the three source repositories |

## Provenance

The numeric engine is ported from
[BZT-CE32-bit21-bit24](https://github.com/bekzodjhan/BZT-CE32-bit21-bit24) v1.4.0
(commit `4c8f8d4`), where it is covered by a full 2^32 sweep and a C/Python parity test.
`modules/numeric/engine/` keeps that code and its comments; `modules/numeric/*.py` wrap it in
the BZT-EC1 interface.

MIT licence — see [`LICENSE`](LICENSE).
