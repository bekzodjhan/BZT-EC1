# BZT log-grid codec — error-bounded compression with a provable relative guarantee

**Author of record** Xudoyberdiyev Bekzodjon Xamroqul o'g'li (Bekzodjhon)
**Status** implemented, tested, measured · **Module** `compression/loggrid.py` · **Tests** `tests/test_loggrid.py`
**Audit** `tools/loggrid_audit.py` · **Date** 2026-12-31

---

## 1. What it is

A lossy codec for float64 sequences that guarantees, for every value `x`:

```
|decode(encode(x)) - x|  <=  eps * |x|
```

The codebook is log-uniform: `x_k = x0 * (1 + 2*eps)^k`. An octave therefore holds
`ln2/(2*eps)` levels instead of the `1/(2*eps)` of a per-octave uniform (float-like) grid.

Why this codebook: the service-vector identity of this project (`docs/BZT_COMPRESSION.md` §3,
`PHASE10_RESULTS.md`) says a format's usable service is capped by its cell count, and that a
per-octave-uniform grid wastes exactly `ln2` of every octave's codes. The log grid is the codebook
that spends none of it.

## 2. Container layout

| bytes | field | meaning |
|---|---|---|
| 5 | `BZLG1` | magic |
| 1 | version | `1` |
| 1 | `eps_exp` | bound is `2^-eps_exp`, stored exactly |
| 1 | `x0_exp` | codebook base `x0 = 2^x0_exp` (signed), default `-30` |
| 8 | count | number of values (LE u64) |
| 8 | exceptions | number of escape-hatch values (LE u64) |
| rest | payload | `lzma(preset=9)` over the code stream |

Code stream, per value:

| code | meaning |
|---|---|
| `0` | escape hatch: the raw float64 follows in the trailing block |
| `1` | exact zero (signed zero collapses to `+0`) |
| `2 + zigzag(k)` | level `k` of the grid, `zigzag(k) = 2k` for `k>=0`, `-2k-1` for `k<0` |

The escape hatch exists so the guarantee holds for **all** inputs, not only sampled ones: a value is
stored verbatim whenever the nearest level would breach `eps*|x|`. In the measured corpora the hatch
was never needed (`exceptions = 0`), which is the expected outcome — the residual would have to sit
within `2^-53` relative of the bound.

## 3. Why the guarantee is exact, not approximate

The encoder picks the nearest level in double, then compares the residual **as a rational** against
`eps*|x|` and corrects by trying `k-1, k, k+1, k+2`. The decision therefore does not depend on the
float rounding of `x0 * step**k`. `verify()` repeats the check with `Fraction` on the decoded float
pair, so a breach would be reported rather than hidden.

## 4. Measured — same data, same bound, against this repository's own baseline

`python3 tools/loggrid_audit.py` (seed 20261231, N = 20 000, bound checked on every value):

| class | eps | log-grid B/value | log-grid max rel. err | bfp bits/value | bfp B/value | bfp max rel. err |
|---|---|---|---|---|---|---|
| log-uniform | 2⁻⁴ | **1.1616** | 5.88e−02 | — | — | **cannot meet the bound** |
| log-uniform | 2⁻⁶ | **1.3986** | 1.54e−02 | — | — | cannot meet |
| log-uniform | 2⁻⁸ | **1.6430** | 3.89e−03 | — | — | cannot meet |
| log-uniform | 2⁻¹⁰ | **2.1108** | 9.76e−04 | — | — | cannot meet |
| smooth | 2⁻⁴ | **0.1342** | 5.88e−02 | 11.50 | 1.4375 | 3.85e−02 |
| smooth | 2⁻⁸ | **0.6098** | 3.89e−03 | 16.50 | 2.0625 | 1.60e−03 |
| smooth | 2⁻¹⁰ | **0.9750** | 9.76e−04 | 18.50 | 2.3125 | 3.64e−04 |
| near-int | 2⁻⁴ | **0.6668** | 5.88e−02 | 16.50 | 2.0625 | 5.61e−02 |
| near-int | 2⁻⁸ | **1.1240** | 3.89e−03 | 20.50 | 2.5625 | 2.95e−03 |
| uniform | 2⁻⁴ | **0.7606** | 5.88e−02 | 22.50 | 2.8125 | 3.91e−02 |
| uniform | 2⁻⁸ | **1.2362** | 3.89e−03 | 26.50 | 3.3125 | 3.01e−03 |
| uniform | 2⁻¹⁰ | **1.5658** | 9.76e−04 | 28.50 | 3.5625 | 8.39e−05 |

Two results worth stating plainly:

1. **On wide-range data, block floating point cannot serve a relative bound at all** — even at 31
   mantissa bits, because a shared block exponent makes the error absolute and destroys the small
   values. This is structural, not a tuning failure.
2. Where bfp can serve the bound, the log grid is **2–11× smaller** at the same *measured* error
   (0.13 vs 1.44 B/value on smooth data at 2⁻⁴).

### Fixed overhead (audit note A-6)

The container costs a **24-byte header** plus lzma framing (≈ 60 bytes total for small inputs), so
`bytes_per_value` on a handful of values is dominated by the header (2 values at `eps = 1/2` report
42 B/value). Compare arms only at `count >= 1000`, which is what every table in this document does.

## 5. ZFP comparison — the repository gate, now measured

`python3 tools/loggrid_vs_zfp.py` (needs `zfpy` + `numpy<2`; seed 20261231, N = 20 000). ZFP 1.x
fixed-accuracy mode takes an **absolute** tolerance, so for a *relative* target it is given its best
possible setting, `tol = eps*max|x|`.

**A) target relative bound `eps` — ZFP cannot serve it:**

| class | eps | log-grid B/value | log-grid violations | ZFP B/value | ZFP max rel. error | ZFP violations |
|---|---|---|---|---|---|---|
| log-uniform | 2⁻⁴ | 1.1616 | **0** | 0.5980 | 1.73e+10 | **17 767 (89 %)** |
| log-uniform | 2⁻⁸ | 1.6430 | **0** | 0.9940 | 7.93e+08 | **17 767 (89 %)** |
| log-uniform | 2⁻¹² | 2.4142 | **0** | 1.4388 | 5.83e+07 | **17 783 (89 %)** |
| smooth | 2⁻⁸ | 0.6098 | **0** | 1.4120 | 3.27e+00 | 1 130 (5.7 %) |
| near-int | 2⁻⁸ | 1.1240 | **0** | 1.8328 | 7.04e+00 | 1 428 (7.1 %) |

ZFP is **smaller** in every row, and **wrong in every row** for a relative guarantee: an absolute
tolerance of `eps*max|x|` destroys the small values, and the relative error reaches 10¹⁰. The
comparison is therefore not a size contest — only one of the two codecs delivers what is asked.

**B) target absolute bound `delta` on data in [0,1] — ZFP and bfp win, log-grid does not apply:**

| delta | log-grid B/value (violations) | ZFP B/value | ZFP violations | bfp B/value | bfp violations |
|---|---|---|---|---|---|
| 1e−02 | 1.1214 (0) | 1.5892 | **0** | **0.8125** | **0** |
| 1e−03 | 1.1214 (8 000) | 1.9640 | **0** | **1.1875** | **0** |
| 1e−04 | 1.1214 (17 614) | 2.4640 | **0** | **1.6875** | **0** |
| 1e−05 | 1.1214 (19 623) | 2.8392 | **0** | **2.0625** | **0** |

On absolute bounds the repository's own block floating point is the cheapest of the three, ZFP is a
close second, and the log grid is simply the wrong tool. **Each codec wins in its own regime.**

This closes the gate in `compression/__init__.py`: the log grid is registered as a *relative-bound*
codec with a measured comparison, not as a general compression win. SZ3 / SPERR / MGARD are still
unmeasured and remain listed as a limitation.

## 6. Limitations

- Lossy by construction; `eps` must be `2^-k` so the header stores it exactly.
- Relative error only, by design (see §5B: absolute workloads belong to bfp/ZFP).
- **SZ3, SPERR, MGARD not measured.** Only ZFP was available in this environment.
- The 0.5288-bit advantage does not appear at power-of-two `eps` in a *fixed-width* packing; this
  container uses varint + lzma, which is where the measured 2–11× comes from.

## 6. Reproduction

```bash
python3 -m pytest tests/test_loggrid.py -q     # 11 tests: bound, signs, zeros, hatch, determinism
python3 tools/loggrid_audit.py                 # the bfp table in §4
/workspace/project/.venv-zfp/bin/python tools/loggrid_vs_zfp.py   # the ZFP tables in §5
```

## 7. Claims register

| id | claim | status |
|---|---|---|
| L-01 | the guarantee holds for every value of the tested corpora | **MEASURED** (0 violations, N = 20 000 × 4 classes × 4 bounds) |
| L-02 | escape hatch makes the guarantee total | **TESTED** (values below the codebook base) |
| L-03 | log grid is 2–11× smaller than bfp at the same measured relative bound | **MEASURED** |
| L-04 | bfp cannot serve a relative bound on wide-range data | **MEASURED** (31 mantissa bits insufficient) |
| L-05 | the codec beats ZFP on a *relative* bound | **MEASURED** — ZFP violates it on 89 % of wide-range values; ZFP is smaller but does not deliver the guarantee (§5A) |
| L-07 | the codec is competitive on *absolute* bounds | **REFUTED** — bfp 0.81–2.06 B/value and ZFP 1.59–2.84 beat it; it is the wrong tool there (§5B) |
| L-08 | SZ3 / SPERR / MGARD compared | **NOT CLAIMED** — unavailable here |
| L-06 | encoding is deterministic (byte-identical re-encode) | **TESTED** |

**Signed:** Bekzodjhon · 2026-12-31
