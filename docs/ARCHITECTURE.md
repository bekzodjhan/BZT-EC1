# Architecture

```
                      +---------------------------+
                      |        core/              |
                      |  Format contract          |
                      |  registry (+ catalogue)   |
                      |  exact error metrics      |
                      |  CLI (bzt-ec1)            |
                      +-------------+-------------+
                                    |
        +---------------------------+---------------------------+
        |                           |                           |
+-------+--------+        +---------+---------+        +--------+--------+
| modules/       |        | modules/compute/  |        | modules/        |
| numeric/       |        | ExactSum, dot,    |        | compression/    |
| a21h14, n9,    |<------>| correctly rounded |        | ai/             |
| p24, q1616,    | dyadic | add / mul         |        | (declared only) |
| posit32        |        +-------------------+        +-----------------+
+-------+--------+
        |
+-------+---------------------------------------------+
| modules/numeric/engine/  (ported, verified)         |
| reference.py  a21.py  v14.py  posit.py              |
+-----------------------------------------------------+
```

## Layers

| layer | rule |
|---|---|
| `core/` | knows nothing about a specific format. It defines `Format`, holds the registry, computes error metrics, and drives the CLI. |
| `modules/numeric/*.py` | adapters: they translate between the `Format` contract (`str`/`int`/`Fraction`/`Decimal`/`float` in, `Fraction` or `"inf"`/`"-inf"`/`"nan"` out) and an engine. |
| `modules/numeric/engine/` | the ported reference implementation. Pure Python, `Fraction` only, no float arithmetic anywhere. |
| `modules/compute/` | depends on `core` and on the *dyadic* capability of a format, never on a concrete format. |
| `modules/compression/`, `modules/ai/` | catalogue entries only: they call `core.declare_unavailable` and contain no code. |
| `benchmarks/` | depends on `core` and on the modules, never the other way round. |

Dependency rule: `core` <- `modules` <- `benchmarks`/`tests`. A module may not import
`benchmarks`, and `core` may not import `modules`.

## The Format contract

```python
class Format:
    info: FormatInfo                      # name, version, bits, layout, domain, specials, status
    def encode(self, value) -> int        # str | int | Fraction | Decimal | float -> code
    def decode(self, code: int)           # code -> Fraction, or "inf" / "-inf" / "nan"
    def validate(self, code: int) -> bool # range + decode without raising
    def to_float(self, code: int) -> float
    def roundtrip(self, value)
    def capabilities(self) -> dict        # signed_zero, infinity, nan, subnormal, dyadic, arithmetic
    def describe(self) -> dict            # JSON-safe metadata for the CLI
```

`decode` never returns a `float` for a finite value: floats cannot represent `1 + 2^-33`, and
the whole point of the ecosystem is that the round trip is exact. Specials are strings so the
result is JSON-serialisable and comparable without float semantics.

## Registry and catalogue

`register(fmt)` adds an available format; `declare_unavailable(name, module, reason)` adds a
gap. `get(name)` raises `UnknownFormat` for a typo and `ModuleUnavailable(reason)` for a
declared gap — a caller can tell the two apart.

## Data flow of one measurement

```
dataset (seeded Fraction list)
   -> fmt.encode(x)            exact rounding, no float
   -> fmt.decode(code)         exact Fraction
   -> error = |decoded - x|    Fraction arithmetic
   -> summarize()              floats only at the reporting boundary
   -> results/*.csv            raw rows, one per (dataset, format)
   -> results/REPORT.md        rendered by benchmarks/report.py
```

## Adding a module

1. Write the engine with `Fraction` only; no float in the encoding path.
2. Add an adapter that satisfies `Format`, with `info.status` set honestly
   (`accept` / `experimental` / `baseline`).
3. Register it in the module's `__init__.py`.
4. Add tests: round trip, edges, monotonicity, fuzz, and a parity test against the engine.
5. Add it to the benchmark `FORMATS` tuple only after the tests pass.
