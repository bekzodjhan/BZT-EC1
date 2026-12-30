# Normative specification

`a21h14.json` is the **single source of truth** for the BZT-A21H v1.4 layout: field positions,
class mapping, BODY and ring formulas, special values, the zone, the rounding and tie rule, the
sort key and the error model. Everything else about the layout is generated from it.

```bash
python3 tools/spec_gen.py            # regenerate generated/ and spec/golden_vectors.csv
python3 tools/spec_gen.py --check    # CI: exit 1 if the tree is stale
python3 tools/layout_inventory.py    # CI: Python vs C vs docs/FORMAT_SPEC.md must agree
```

| artifact | contents |
|---|---|
| `generated/a21h14_layout.py` | constants for Python (`CLASS_SHIFT`, `M`, `F`, masks, `CANON_INF`, ...) |
| `generated/a21h14_layout.h` | the same constants as C `#define`s |
| `spec/golden_vectors.csv` | codes the **spec** determines without a search: specials, integers, a class tie, a uniform-only value, overflow, underflow — each with the value the spec says it decodes to |

Every generated file starts with the SHA-256 of the spec it came from. `tests/test_spec_generated.py`
checks three things that a hand-written constant cannot: the files are fresh, the engine's layout
equals the generated one, and the native library reproduces every golden vector.

## Why the generator does not read the engine

A generator that derives its numbers from the implementation proves only that the implementation
agrees with itself. The constants here come from `a21h14.json`; the *test* is what compares them to
the engine and to `csrc/`. That is the direction of the evidence: spec → code, checked by test.

## Adding a format

Copy `a21h14.json`, change the fields, and the validator will reject any layout that does not tile
the 32-bit word, whose bias is not `2^(E-1)-1`, whose `k_scale` is not `bias + M`, or whose zone is
not `2^N`. Then extend `tools/spec_gen.py`'s `spec_codes()` with the vectors that format makes
interesting. Do not hand-write a header.
