# Master architecture

Six engines, one registry, one error contract. Nothing here is a universal format: the system
picks a module per workload, states the reason, and falls back safely when a promise cannot be
kept.

```
                    +------------------------------------------+
                    |  Common Core (core/)                     |
                    |  Format contract, registry, error types, |
                    |  exact metrics, CLI                      |
                    +----+---------------+-----------------+---+
                         |               |                 |
        +----------------+     +---------+--------+   +----+-------------+
        | Adaptive       |     | Reliable       |   | Decision &       |
        | Representation |     | Compute        |   | Verification     |
        | Engine         |     | Engine         |   | Engine           |
        | formats/       |     | modules/compute|   | selector/        |
        | modules/numeric|     | ExactSum, dot, |   | requirements,    |
        |                |     | rounded add/mul|   | policy, fallback |
        +--------+-------+     +----------------+   +----+-------------+
                 |                                       |
        +--------+--------+     +------------------+     |
        | Adaptive        |     | Adaptive AI      |     |
        | Compression     |     | Precision Engine |     |
        | Engine          |     | ai_precision/    |     |
        | compression/    |     | int8/4, fp16,    |     |
        | gorilla, bfp,   |     | bf16, fp8, fp4   |     |
        | zlib, catalogue |     +------------------+     |
        +-----------------+                              |
                 +---------------------------------------+
                              benchmarks/ + experiments/
```

## 1. Common Core (`core/`)

| element | contract |
|---|---|
| `Format` | `encode(value) -> int`, `decode(code) -> Fraction \| "inf" \| "-inf" \| "nan"`, `validate`, `ulp(value)`, `capabilities()`, `describe()` |
| registry | `register`, `get`, `names`, `declare_unavailable(name, module, reason)` |
| errors | `BztError` → `UnknownFormat`, `ModuleUnavailable`, `InvalidCode`, `EncodeError`, `UnsupportedValue` |
| metrics | exact absolute/relative error, ULP (via the format's own grid), RMSE, L1/L2/L∞ norm, bound violations |
| CLI | `list-modules`, `inspect-format`, `encode`, `decode`, `select`, `self-test`, `test`, `benchmark`, `reproduce-report`, `experiment` |

`decode` never returns a float for a finite value: a float cannot hold `1 + 2^-32`, which is the
property the whole ecosystem exists to preserve. Specials are strings so the result is
JSON-serialisable.

## 2. Adaptive Representation Engine (`formats/`, `modules/numeric/`)

| format | role | status |
|---|---|---|
| `a21h14` | BZT-A21H v1.4, 2-bit class field, absolute-error zone `[1,128)` | ACCEPT |
| `a21h14_n9` | wider zone, 19-bit significand | EXPERIMENTAL |
| `p24` | IEEE binary32, exact encode/decode, the oracle | baseline |
| `q1616` | fixed point, overflow raises | baseline |
| `posit32` | posit es = 2 | baseline |
| `a21h_n5..n9` | zone-width ablation of the same engine (`F = 29 - N`) | EXPERIMENTAL |
| `a21h1h`, `a21h1u` | one-class-bit ablation: 22-bit significand, hull or uniform ring | EXPERIMENTAL |

Two verifications of the code space exist: the exhaustive C sweep over all 2^32 codes for six
formats (`bzt-ec1 exhaustive`, `results/exhaustive.csv`, `value_lost = 0`) and the 200,000-code
sampling in the Python tests.

Two implementations of `a21h14` exist: the Python reference (source of truth) and the C library
in `csrc/` (38.6 ns encode, 4.9 ns decode). `tests/test_native_parity.py` compares 40,000
encode/decode cases bit for bit; `bzt-ec1 self-test` refuses to report a native pass without it.

## 3. Reliable Compute Engine (`modules/compute/`)

`ExactSum` accumulates integer bins per exponent, so a dot product is exact and rounded once at
the end. It works for **every dyadic format** (p24, q1616, a21h14) because it asks the format for
`dyadic(code) = (sign, p, k)` instead of assuming a grid. That is the fix for the inherited
F-A16 defect, and `tests/test_regression_fa16.py` pins it.

## 4. Adaptive Compression Engine (`compression/`)

| component | what it is | status |
|---|---|---|
| `gorilla` | Gorilla XOR codec, lossless, exact bit count | baseline (measured) |
| `split` | field-split streams (class/exponent/payload) + zlib, for both formats | baseline (measured) |
| `bfp` | block floating point, shared exponent, lossy | baseline (measured) |
| zlib | generic byte compressor over packed codes | baseline (measured) |
| `bzt-p`, `bzt-2l` | the author's codecs | **unavailable** — need a fair ZFP/SZ3 comparison |

## 5. Adaptive AI Precision Engine (`ai_precision/`)

Quantizers that ML actually uses, as baselines: `int8`, `int4`, `int8_block32`, `int4_block32`,
`fp16`, `bf16`, `fp8_e4m3`, `fp4_e2m1`. Each is fitted per dataset (`fit`), each reports
bits/value and error. The NaN/overflow layout is explicit per family (`nan_mode`), because
getting it wrong changes the saturation threshold by 2x.

## 6. Decision & Verification Engine (`selector/`, `experiments/`)

`selector.choose(values, Requirements)`:

1. capability filter (dyadic, infinity, signed zero, bit budget);
2. exact measurement on the workload (error, refusals, encode time — native path when built);
3. requirement filter (max relative/absolute error, latency);
4. ranking: fastest survivor first, then smallest error;
5. **fallback**: if nothing survives, return `p24` with `fallback=True` and the exact violations.

Every decision carries the numbers it was based on, so a reader can audit it without re-running.

`experiments.record()` writes one immutable JSON per run (id, UTC time, commit, dirty paths,
hypothesis, method, dataset + checksum, environment, parameters, command, metrics, status,
limitations, decision, artifacts). `record()` refuses to overwrite; `verify()` checks
completeness.

## Repository layout (§13 mapping)

| brief | here | note |
|---|---|---|
| `core/` | `core/` | as specified |
| `formats/` | `formats/` (public) + `modules/numeric/` (implementation) | the engine keeps its verified file names; `formats` is the import surface |
| `compression/` | `compression/` | real baselines + catalogue entries |
| `ai_precision/` | `ai_precision/` | quantizers |
| `compute/` | `modules/compute/` | exact accumulation |
| `selector/` | `selector/` | policy engine |
| `benchmarks/`, `datasets/`, `tests/`, `docs/`, `examples/`, `tools/` | same | `tools/` holds the CLI entry (`core/cli.py`, installed as `bzt-ec1`) |
| `proofs/` | `docs/PROOFS.md` | proofs are prose here; no formal artefact yet |
| `experiments/` | `experiments/records/*.json` | immutable run records |

Migration policy: `modules/numeric/engine/` is a port of verified code and is never edited in
place; behaviour changes go into the adapters and are covered by a parity test. A future move of
`modules/numeric` into `formats/` is a mechanical change that must keep
`tests/test_engine_parity.py` green.

## Versioning and compatibility

* `MAJOR.MINOR.PATCH`; a format's `info.version` is independent of the package version.
* A codec or format change that alters any code's meaning requires a major bump and a migration
  note in `CHANGELOG.md`.
* `Format.describe()` is the machine-readable contract; `docs/FORMAT_SPEC.md` is the human one.
  Both must change together.

## What the architecture refuses to do

* Force every module into one universal format.
* Return a format that violates a stated requirement (it falls back and says why).
* Report a native or accelerated number it did not measure on this machine.
* Claim energy savings without an energy measurement (none is available here).
