# BZT-EC1

A verified numeric ecosystem: one interface, one registry, one selector, one benchmark protocol,
one audit trail — and no claim that is not backed by a number in `results/` and a record in
`experiments/`.

**Research preview (v0.21.0).** Not production-ready;
[docs/RELEASE_CHECKLIST.md](docs/RELEASE_CHECKLIST.md) lists exactly why.

The flagship format is **BZT-A21H v1.4**: a 32-bit adaptive format that spends two class bits to
keep the integer part of a value exact inside `[1,128)`. Inside that zone its absolute error is
32x lower than IEEE binary32 and 258x lower near an integer, it never violates a `2^-20` absolute
bound where binary32 violates 197 of 400 values, and its native encoder runs in 39.5 ns
(median, IQR 1.3, n=30). Outside the zone it is 4x worse in relative error than binary32 — and
every table says so.

## Measured advantages

Every advantage this repository claims is measured, with the formula and the source file, in
[`docs/ADVANTAGES.en.md`](docs/ADVANTAGES.en.md) ([o'zbekcha](docs/ADVANTAGES.uz.md)). That file
lists the directions where we **win**, the directions where the baseline wins, and how to read each
ratio.

Headline, against binary32 (`p24`):

| direction | ours | baseline | ratio | verdict |
|---|---|---|---|---|
| max abs error, `[1,128)` | `1.189e-07` | `3.812e-06` | **32.05x** | win |
| max abs error, near integers | `1.479e-08` | `3.809e-06` | **257.56x** | win |
| max abs error, `[-1,1)` | `1.190e-07` | `2.963e-08` | 0.25x | **we lose 4x** |
| exact accumulation | `1.562e-07` | `1.155e-06` | **7.4x** | win |
| encode speed, C | `45.2 ns` | `0.894 ns` | 0.02x | **we lose 50x** |

The losing rows are in the table on purpose: a report that lists only wins cannot be used to decide
anything. The advantage is real inside `[1,128)` and on currency-sized values, and it is paid for in
encode cost.

## Repository layout

```text
spec/                # normative JSON + generated constants + golden vectors
tools/               # spec validator/generator, layout inventory
generated/           # do not edit: emitted from spec/
reports/audit/       # issue register and layout inventory
core/                # Python reference: codec, arithmetic, selector, CLI
csrc/                # C implementation, byte-parity selftests, benchmarks
formats/ selector/   # format registry and selector policy
proofs/              # written error, limit and nearest-code arguments
results/             # every number quoted in this file
experiments/         # run records behind results/
docs/                # protocol, release checklist, design notes
tests/               # pytest suites
```

## The family, and why there is more than one format

`proofs/limits.md` proves that no 32-bit format can be best on every axis: binary32's own
relative accuracy already uses 99.2% of the code space, so improving the zone by even one bit
costs a bit of relative accuracy (8,388,608 codes short, computed in `tests/test_limits.py`).
This repository therefore ships a family and a selector:

| member | best at | worst absolute error in `[1,4)` | relative outside | encode (Python) |
|---|---|---|---|---|
| `p24` (binary32) | relative accuracy over the full range | 1.18e-07 | **5.95e-08** | 7.4 µs |
| `a21h14` (A21H) | seven-binade zone, near-integer refinement | 1.18e-07 | 2.38e-07 | 98.9 µs |
| **`z4`** | **absolute accuracy in `[1,4)`** | **3.70e-09** | 2.0e-07 | 8.2 µs |
| `z16` | `[1,16)` | 1.49e-08 | 1.2e-07 | 8.2 µs |
| `z64` | `[1,64)` — halves the error on telemetry data | 5.96e-08 | 1.2e-07 | 8.2 µs |
| `z128` | A21H's zone with a 15x faster encoder | 1.19e-07 | 1.2e-07 | **6.5 µs** |
| `posit32` | tapered relative accuracy near 1 | 7.39e-09 | 1.06e-04 near its range edge | 12.4 µs |
| `q1616` | integer hardware | 7.57e-06 | — | 1.6 µs |

`python3 tools/design_space.py` reproduces the table and prints the non-dominated set.

The encode column is the **Python reference implementation**. Inside C the same two encoders cost
31.5 ns (A21H) and 33.5 ns (Z) — the 15x Python gap is the candidate search, not the arithmetic
(`results/native_z.csv`, `csrc/bench_z.c`). ML: training a tiny MLP in any of these formats does not
move the loss (0.23818 for all of them, bf16 control 0.24117) — they are neutral, not an ML win.

## Status

| engine | item | status | evidence |
|---|---|---|---|
| representation | `a21h14` (BZT-A21H v1.4) | **ACCEPT** | `results/accuracy.csv`, 257 tests |
| representation | `a21h14_n9` | EXPERIMENTAL | registered and tested, not benchmarked |
| representation | `p24`, `q1616`, `posit32` | baselines | exact implementations |
| representation | native C path (`csrc/`) | **ACCEPT** | 40,000-case bit-parity test, 38.6 ns encode |
| representation | zone-width variants `a21h_n5..n9` | EXPERIMENTAL | ablation only (`results/zone_width.csv`) |
| representation | one-class-bit variants `a21h1h`, `a21h1u` | EXPERIMENTAL | ablation only (`results/class_bits.csv`) |
| verification | exhaustive 2^32 sweep | **ACCEPT** | `results/exhaustive.csv`: 6 formats, `value_lost = 0` |
| compute | exact sum / dot / rounded add-mul | **ACCEPT** | exact for every dyadic code |
| compression | Gorilla, BFP, zlib, field-split | baselines, measured | `results/compression.csv` |
| compression | **ZFP 1.0.1** (optional `zfpy`) | state-of-the-art baseline, measured | `results/compression.csv`, codec `zfp` |
| compression | `bzt-p`, `bzt-2l` | **unavailable** | need a ZFP/SZ3 comparison first |
| ai precision | int8/4, fp16, bf16, fp8, fp4 | baselines, measured | `results/quant.csv` |
| ai precision | `qdi`, `kv-cache` | **unavailable** | need a real model and a task metric |
| decision | `selector` with safe fallback | **ACCEPT** | `bzt-ec1 select`, `tests/test_selector.py` |
| verification | immutable experiment records | **ACCEPT** | `experiments/records/`, `bzt-ec1 experiment verify` |

## Quick start

```bash
git clone https://github.com/bekzodjhan/BZT-EC1.git && cd BZT-EC1
python3 -m pip install -e ".[test]"
make -C csrc libbzt.so                   # optional: native path (38.6 ns encode)

bzt-ec1 list-modules
bzt-ec1 self-test                        # formats + native parity
bzt-ec1 select --dataset market_cents --max-abs 1e-6
bzt-ec1 select --dataset market_cents --max-abs 1.2e-7 --max-rel 1.2e-7
bzt-ec1 select --max-abs 1e-8 --candidates z4,z128   # restrict the candidate set
bzt-ec1 encode a21h14 1.0000001          # -> 0x0049AD7F
bzt-ec1 test --all                       # 257 tests
bzt-ec1 benchmark --suite all            # writes results/*.csv + experiment records
bzt-ec1 benchmark --suite c-arith   # C vs the Fraction reference, ns/op -> results/c_arith.csv
bzt-ec1 benchmark --suite ml-ops         # dot, matmul, softmax, accumulation (36 rows, ~2 s)
bzt-ec1 benchmark --suite ring-window    # ±2 seed window vs. the true nearest ring index
bzt-ec1 benchmark --suite indep-encode   # spec-only encoder vs. the engine, per dataset
make -C csrc sanitize                    # ASan+UBSan fuzz: adaptive layouts + all 4 Z members
bzt-ec1 exhaustive --shards 4 --stride 1009   # all 2^32 codes x 6 adaptive formats (~4 min)
bzt-ec1 exhaustive --z --shards 8             # all 2^32 codes x 4 Z members (~40 s)
bzt-ec1 experiment verify
bzt-ec1 reproduce-report
python3 examples/price_ledger.py
```

The selector explains itself:

```
$ bzt-ec1 select --dataset market_cents --max-abs 1e-6
format      : a21h14
reason      : a21h14 is the fastest candidate that meets every requirement: max relative error
              3.773e-08, max absolute error 1.175e-07, <timing> measured on 200 values.
              z128 was rejected by the ranking (slower: <timing>) even though its max relative
              error is 1.014e-07.
trade-offs  : vs p24: encode speed <timing>; vs q1616: relative error 84.40x (worse for a21h14)
              ... 7 more lines, one per rejected format
measured    :
  format         max rel     max abs  median abs   ns/value  path
  a21h14       3.773e-08   1.175e-07   5.990e-08   <timing>  native
  p24          5.225e-08   3.801e-06   1.043e-06   <timing>  python
```

The accuracy columns are reproduced exactly by
`python3 -c "from core.cli import main; main()" select --dataset market_cents --max-abs 1e-6
--csv results/selector_market_cents.csv`, and `claims.json` re-checks them from that file.
`<timing>` is left blank on purpose: ns/value moves by tens of percent between runs on the same
machine, so quoting a digit here would be quoting noise. An earlier version of this block named
`posit32` as the rejected candidate and printed concrete timings; the ranking has since moved to
`z128`, which is why the block is regenerated rather than hand-maintained.

When no candidate can meet a requirement it falls back to binary32 and lists the violations — it
never silently returns a format that breaks a promise.

The candidate set is the eight shipped formats, so the ranking now covers the Z family. Two
workload shapes show why the family exists (`tests/test_selector.py` pins both):

```
$ bzt-ec1 select --max-abs 1e-8 --values unit.txt          # values in [1,2)
format      : z4        max abs 3.70e-09   (a21h14 rejects at 1.19e-07)

$ bzt-ec1 select --max-abs 1e-7 --values near_integer.txt  # integers + 1e-9 near 100
format      : a21h14   max abs 4.44e-13   (every Z member is on its 2^-22/2^-23 grid)
```

Inside a model's loops the same property shows up as numbers (`results/ml_ops.csv`): a dot
product of length 4096 in z128 is 1.6e-09 against exact, sequential float32 2.7e-07 and fp16
3.2e-04; 10,000 gradients of 1e-3 summed onto 1e3 lose 0.29% of the increment with exact
accumulation against 7.5% in float32.

Z arithmetic is exact-then-round: `add`, `sub`, `mul`, `div` are correctly rounded
(`|err| <= 0.5 ulp`), and `dot`/`sum` round once at the end, so their error does not grow with the
length of the sum. `docs/FORMAT_SPEC.md` states the rules; `tests/test_z_arithmetic.py` measures
them.

## C arithmetic

`csrc/zarith.c` implements `add`, `sub`, `mul`, `div`, `fma`, `sum` and `dot` on exact dyadics with a
768-bit fixed-point accumulator, rounding once through the same nearest-even rule as the encoder.
`tests/test_c_zarith.py` proves it agrees with the Python reference bit for bit; `bzt-ec1 benchmark
--suite c-arith` reports the cost (z128: add 47 ns, mul 13 ns, div 29 ns, exact dot 13.2 ns/element).

The trade is explicit: exact accumulation is ~15× slower than a vectorised float32 dot and keeps the
error at the final rounding instead of letting it grow with the length of the sum.

`fma` is defined and correctly rounded (≤ 0.5 ulp), and the measurement says what it is for: it
removes the product rounding, so it wins a scalar cancellation, but in a running sum it produces the
same total as `mul`+`add` — `sum`/`dot` is 63× closer to the exact value on the same loop.

## Archive

`archive/` keeps the earlier generations unchanged, with provenance (repository, commit, path):
BZT-P (a time-series codec), BZT-2L / BZT-Float (a telemetry codec built on BZT-R32) and
`bztqdi` (BZT-R32 plus the posit and bfloat16 references that questioned it). The A21H / "CE32"
line never left this repository, so it is preserved in place — one module per generation — and the
map is in `archive/README.md`.

The archived modules are compiled by `tests/test_archive.py` and never imported: several of them
download data and shell out to a compiler.

## The result that matters

Same 32 bits, same inputs, exact rational reference:

| dataset | p24 | **a21h14** | q1616 | posit32 |
|---|---|---|---|---|
| `[-128,128]`, max abs | 3.81e-06 | **1.19e-07 (32x)** | 7.63e-06 | 4.76e-07 |
| near-integer, median abs | 9.92e-07 | **2.74e-09 (362x)** | 4.00e-06 | 1.27e-07 |
| `[-1,1]`, max **rel** | 5.48e-08 | 2.00e-07 (**3.7x worse**) | 7.5e-03 | 8.13e-09 |
| `2^-20` violations on `[-128,128]` | 197/400 | **0/400** | 354/400 | 0/400 |
| native encode | 0.95 ns (hardware cast) | 38.6 ns | - | - |

10,000-trade ledger (`examples/price_ledger.py`): A21H notional error **6.996e-05** vs binary32
6.172e-04 vs Q16.16 4.193e-04.

## Two results from the ablation

**Zone width (`N`)** — a wider zone does *not* buy absolute precision, it costs it, because
`F = 29 - N`:

| N | F | median in-zone abs | `2^-20` violations | in-zone share |
|---|---|---|---|---|
| 5 | 24 | **1.32e-08** | 1186 | 0.38 |
| 6 | 23 | 2.91e-08 | 780 | 0.47 |
| **7** | 22 | 5.90e-08 | **4** | 0.64 |
| 8 | 21 | 1.18e-07 | 4 | 0.64 |
| 9 | 20 | 1.60e-07 | 4 | 0.64 |

`N = 7` is the smallest width that keeps the promise up to 128, and among those it is the most
precise. The design rule is "the smallest zone that covers the workload", not "wider is better".

**Verification (P0 audit)** — a decoder written from the spec, sharing no code with the engine,
reproduces **400,000 random codes with 0 mismatches**; brute force over both grids finds **0
counterexamples in 80,000 values** to the ±2 nearest-code search; CI now fails if the C/Python
parity suite would skip. Findings and verdicts: `docs/AUDIT_P0.md`.

**ML (toy, honest)** — training a small MLP with weights rounded through each format after every
step: A21H 0.2382 test loss = float64 0.2382, fp16 also 0.2382, **bf16 control 0.2412**. The format
is not an ML accuracy lever at 32 bits; the control shows the measurement can see one.

**3-D fields (110,592 values, `48^3`), same `2^-20` bound** — A21H + field-split needs
**11.43 / 15.38 / 20.88** bits/value on the three fields, ZFP 1.0.1 needs **24.20 / 24.25 / 30.70**
and is 4x less accurate. The advantage is not a small-array artefact.

**Field-split compression (O5)** — splitting class/exponent/payload and zlib-ing each stream
recovers 16 % for A21H on telemetry (28.56 → 23.93 bits/value) but binary32 gains too, so the
compression deficit is intrinsic. A21H wins on exactly one series (`domain_activations`, 19.29 vs
19.96 bits/value).

## Does the second class bit pay? (measured)

| dataset | `a21h14` (2 bits, 21 sig) | `a21h1u` (1 bit, uniform) | `a21h1h` (1 bit, hull) |
|---|---|---|---|
| `market_cents` | 1.19e-07 | **5.95e-08** | 9.51e-07 |
| `near_integer` | 1.48e-08 | 5.96e-08 | **7.44e-09** |
| `domain_telemetry` | 1.19e-07 | **5.94e-08** | 9.52e-07 |
| `synthetic_uniform_pm128` | 1.19e-07 | **5.96e-08** | 9.53e-07 |
| `adversarial` | 1.19e-07 | **0** | 8.35e-07 |

The one-bit uniform variant wins five of six datasets by 2x, but each one-bit variant has a 4-8x
failure mode while `a21h14` is never worse than 4x the best: the second class bit buys
**worst-case robustness**, not average accuracy.

## Against the state of the art (ZFP 1.0.1)

At the same absolute error bound (`2^-20`), bits per value:

| series | A21H + zlib | p24 + zlib | ZFP 1.0.1 |
|---|---|---|---|
| `market_cents` | 32.22 | **29.38** | 33.12 |
| `near_integer` | 30.92 | **25.60** | 33.12 |
| `domain_telemetry` | 28.56 | 25.69 | **27.20** |
| `domain_simulation` | **20.57** | 16.22 | 29.11 |
| `domain_activations` | **17.76** | 18.48 | 23.25 |
| `synthetic_heavy_tail` | 31.04 | 30.38 | **28.48** |

A21H + a generic codec needs fewer bits than ZFP on **4 of 6** series; ZFP wins on 2; binary32 +
zlib wins on the two price series. At equal rate (16 bits), fp16 is about 2x more accurate than
ZFP on this data. `pip install -e ".[bench]"` enables the ZFP rows; without it the benchmark writes
`absent`, never a guess.

## What the numbers refuse to support

* Not a general float replacement: 4x worse relative error outside `[8,128)`.
* Not a win per bit against ML formats: at 16 bits fp16 gives 4.4e-04 relative; A21H needs 32
  bits for 3.8e-08. `docs/CLAIMS_LEDGER.md` C13 and C14 are **rejected**.
* Not a compression win *at equal raw bits*: A21H codes compress worse than binary32 under zlib
  (28.56 vs 25.69 bits/value), and Gorilla XOR loses on noisy float series (33.0 vs 32 raw). At
  *equal error bound* the picture reverses on most series — both rows are in the ledger.
* Not fast in Python: 156 us per encode in the reference implementation.
* Not novel by any published claim: no prior-art search has been done
  (`docs/PRIOR_ART_REVIEW.md`).

## Documentation

| file | content |
|---|---|
| [`docs/MASTER_ARCHITECTURE.md`](docs/MASTER_ARCHITECTURE.md) | six engines, contracts, layout mapping |
| [`docs/FORMAT_SPEC.md`](docs/FORMAT_SPEC.md) | bit layouts, specials, worked examples |
| [`docs/ALGORITHMS.md`](docs/ALGORITHMS.md) | encode/decode, exact accumulator, complexity |
| [`docs/PROOFS.md`](docs/PROOFS.md) | proved / measured / conjecture, kept apart |
| [`docs/CLAIMS_LEDGER.md`](docs/CLAIMS_LEDGER.md) | every claim, its evidence level, its status |
| [`docs/RESULTS_SUMMARY.md`](docs/RESULTS_SUMMARY.md) | results, Pareto, and the losses |
| [`docs/BENCHMARK_PROTOCOL.md`](docs/BENCHMARK_PROTOCOL.md) | controls, metrics, gaps |
| [`docs/GLOBAL_COMPUTING_SYSTEMS_AUDIT.md`](docs/GLOBAL_COMPUTING_SYSTEMS_AUDIT.md) | formats, compute, compression, AI — with local evidence |
| [`docs/BZT_RESEARCH_OPPORTUNITIES.md`](docs/BZT_RESEARCH_OPPORTUNITIES.md) | 8 hypotheses with rejection criteria |
| [`docs/PRIOR_ART_REVIEW.md`](docs/PRIOR_ART_REVIEW.md) | the search that has not happened |
| [`docs/KNOWN_LIMITATIONS.md`](docs/KNOWN_LIMITATIONS.md) | 28 limits, stated as limits |
| [`docs/KNOWN_ISSUES.md`](docs/KNOWN_ISSUES.md) | defect registry with reproductions |
| [`docs/SECURITY_AND_ROBUSTNESS.md`](docs/SECURITY_AND_ROBUSTNESS.md) | fuzzing, totality, the silent-corruption case |
| [`docs/RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md) | Definition of Done, item by item |
| [`datasets/MANIFEST.md`](datasets/MANIFEST.md) | every dataset, its generator and why it exists |
| [`docs/DECISIONS.md`](docs/DECISIONS.md) | architecture decisions and why |
| [`docs/RESEARCH_LOG.md`](docs/RESEARCH_LOG.md) | session log with commands and findings |
| [`docs/AUDIT.md`](docs/AUDIT.md) | P0 audit of the three source repositories |
| [`docs/ROADMAP.md`](docs/ROADMAP.md) | P0–P9 phases and exit criteria |

## Provenance

The numeric engine is ported from
[BZT-CE32-bit21-bit24](https://github.com/bekzodjhan/BZT-CE32-bit21-bit24) v1.4.0 (commit
`4c8f8d4`), where it is covered by a full 2^32 sweep. The C path in `csrc/` is the same port.

MIT licence — see [`LICENSE`](LICENSE). The licence is not an endorsement.
