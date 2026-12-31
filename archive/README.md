# Archive — every generation, kept, not run

The brief for this repository says the older work must not be deleted and every generation must be
kept separately. This directory holds the earlier BZT code as it was published, unchanged, with
provenance. Nothing here is imported by the package, the tests, or the benchmarks.

## Provenance

| directory | source repository | commit | what it is |
|---|---|---|---|
| `theory/bztp` | `bekzodjhan/Bekzodjon-Teoriyasi` | `33be259` | BZT-P: a block codec for time series (bounded-error quantisation + zstd/LZMA). Its own README states it claims no novelty. |
| `theory/bztx` | `bekzodjhan/Bekzodjon-Teoriyasi` | `33be259` | BZT-2L / BZT-Float: a two-layer codec for spacecraft telemetry with a stated maximum relative error. Contains `bzt_float.py` (Gorilla XOR + BZT-R32 hull residual, block bound `(hi-lo)·2^-25`) and the adaptive/orbital experiments around it. |
| `qdi/bztqdi` | `bekzodjhan/Bekzodjon-BZT-X-QDI` | `dcba259` | BZT-R32 and the posit/bfloat16 references used to question it: `formats.py` holds `bzt32_encode/decode`, `posit_encode/decode` (es = 2), `bztd_encode/decode`. |
| `qdi/*.md` | `bekzodjhan/Bekzodjon-BZT-X-QDI` | `dcba259` | `BZTD_ARITHMETIC.md` (distance-only KL bound, one-log logit, exact JS midpoint), `BZTR32_BOUNDARY_REPORT.md`, `BZT_LEDGER_REPORT.md`. |

Same author, MIT, same licence as this repository.

## What each generation actually claimed

**BZT-R32** (`qdi/bztqdi/formats.py`) is the generation the Z family descends from:

```
bit 31     : hull side (0 -> x = d, 1 -> x = 1 - d)
bits 0..30 : binary32 exponent + mantissa of d = min(x, 1 - x)
```

It stores `d` at its own magnitude, so `p = 1 - 1e-7` keeps 2^-24 *relative* error on `1 - p`
instead of the 30% that binary32 gives at magnitude 1. Its own docstring is careful about the
limit: below 0.5 the code is bit-identical to binary32, and the domain is `[0, 1]` only. The
"hull" idea — spend bits where the value loses them — is the idea this repository's zone (mode 01)
generalises to `[1, 2^m)` with a per-member grid.

**BZT-2L / BZT-Float** (`theory/bztx/bzt_float.py`) wraps that hull code into a container:
lossless Gorilla-XOR mode, and a lossy mode with a per-block bound `|x̂ - x| <= (hi - lo)·2^-25`
because the residual is kept with 24-bit relative precision and round-to-nearest halves it. It is a
codec, not a 32-bit number format: the 32 bits describe a residual inside a block, not a value on
its own.

**BZT-P** (`theory/bztp`) is a different line entirely — compression of time series with a stated
error tolerance, benchmarked against SZ3 and ZFP. It is kept because the brief asks for it, not
because it shares a mechanism with the formats here.

## Where the CE32 lineage lives

The A21H family — the "BZT-CE32 V2/V3" line — is not in this archive because it never left this
repository; it is in the package itself, one file per generation:

| generation | file | status |
|---|---|---|
| A21 (BODY/RING, 2-bit class) | `modules/numeric/a21h.py` | historical, kept for the ablations |
| A21H1 (one class bit) | `modules/numeric/a21h1.py` | experimental, `a21h1h` / `a21h1u` |
| A21H v1.4 (2-bit class, `N = 7` zone) | `modules/numeric/a21h14.py` | **ACCEPT**, the shipped adaptive format |
| A21H N=9 ablations | registered as `a21h14_n9`, `a21h_n5..n9` | experimental, Python-only (see `docs/KNOWN_LIMITATIONS.md`) |
| Z family (zone instead of ring) | `modules/numeric/zfamily.py` | experimental, `z4`/`z16`/`z64`/`z128` |
| IEEE binary32, Q16.16, posit32 | `modules/numeric/{p24,q1616,posit32}.py` | baselines |

Every one of those is reachable through the registry and covered by the tests, so the "keep every
generation" rule is satisfied inside the package as well as here.

## Do not import this code

Several archived modules fetch from the network and shell out:

* `theory/bztx/realdat.py`, `omni_long.py`, `orbital.py` — `urllib` downloads (NASA SPDF, JPL
  Horizons, SatNOGS).
* `theory/bztx/native.py`, `run_all.py` — `subprocess` (compiler invocation, module runner).
* `qdi/bztqdi/*` — `numpy` at import time.

`tests/test_archive.py` therefore only **compiles** the archived files (`py_compile`), which proves
they are intact Python without executing any of them. Anything in this directory that disagrees
with `docs/FORMAT_SPEC.md` is history, and the spec wins.
