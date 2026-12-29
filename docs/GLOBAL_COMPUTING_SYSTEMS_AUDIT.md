# Global computing systems audit

What the surrounding systems do, where they stop, and what this repository has actually measured
about them. No claim here is copied from a README: each row that says "measured" points at a file
in `results/`.

## 1. Numeric formats

| system | what it solves | where it stops | local evidence |
|---|---|---|---|
| IEEE binary16 | 16-bit storage, hardware support | 11-bit significand, range 6e-5..65504, overflow to inf | `results/quant.csv`: fp16 max abs 3.1e-2 on `market_cents` |
| bfloat16 | same exponent range as binary32, cheap conversion | 8-bit significand: 3.7e-3 relative on the same data | `results/quant.csv` |
| IEEE binary32 | the default: 24-bit significand, 8-bit exponent | relative error 6e-8; no absolute-error guarantee | `results/accuracy.csv` |
| binary64 | 53-bit significand | still not exact; 2x storage | not measured here (out of scope) |
| posit32 (es=2) | tapered precision, no overflow, one NaN | regime bits cost precision near 1; no infinity; decode is data-dependent | `results/accuracy.csv`: best relative error (6.7e-9), slower (13.1 us) |
| fixed point Q16.16 | exact cents, integer arithmetic | 16 bits of integer range; overflow must be handled; 100 % relative error near zero | `results/accuracy.csv`: max rel 3.2e-6, `domain_simulation` max rel 1.0 |
| FP8 E4M3 / FP4 E2M1 | 2x-8x smaller tensors | 3 / 1 mantissa bits; saturation, not overflow | `results/quant.csv` |
| block floating point | shared exponent per block, cheap | error set by the block peak, not the value | `results/compression.csv`: 9.5 bits/value, max abs 3.1e-2 |
| A21H v1.4 | absolute-error zone `[1,128)`, exact accumulation | 21-bit significand outside the zone; 40x slower than a hardware cast | `results/accuracy.csv`, `results/native_bench.csv` |

**What the audit says about the BZT idea.** An absolute-error zone is a real, measurable property:
it removes every `2^-20` violation on `[-128,128]` where binary32 has 197/400. It is not free: the
same bits cost 4x relative precision outside the zone, and the encoder costs 40x a hardware cast.
Both sides are in the tables.

## 2. Compute problems

| problem | what it does | local evidence |
|---|---|---|
| rounding | half-ulp is the floor; every format here meets it (`max_ulp = 0.50`) | `results/accuracy.csv` |
| absorption | a small addend disappears into a large one | `tests/test_compute_exact.py::test_accumulation_keeps_the_tiny_terms`: `(1+2^-32)-1` is exact in A21H, 0 in binary32 |
| catastrophic cancellation | `a - b` loses relative precision | same test family; the exact accumulator removes it |
| accumulation drift / order | float sums depend on order | `ExactSum` is order-independent by construction (integer bins) |
| non-associativity | `(a+b)+c != a+(b+c)` | implied by the above; the exact path is associative |
| condition number | amplifies input error | **not measured** — a gap (see `BZT_RESEARCH_OPPORTUNITIES.md` O4) |
| subnormal performance | slow paths on some CPUs | **not measured** — no counter access here |
| deterministic execution | needed for reproducible science | the exact path is deterministic; float paths are not claimed to be |

## 3. Compression

| system | idea | local evidence |
|---|---|---|
| Gorilla (XOR + windows) | slowly changing values share high bits | `results/compression.csv`: 33.0 bits/value on noisy telemetry (**worse than 32 raw**), <8 bits on slowly changing integers (`tests/test_compression.py`) |
| zlib (DEFLATE) | generic byte redundancy | 25.7 bits/value on binary32 telemetry, 28.6 on A21H |
| block floating point | shared exponent per block | 9.5 bits/value, max abs error 3.1e-2 |
| **ZFP 1.0.1** | error-bounded lossy array compression, block transform | **measured** (`zfpy`): at `2^-20` absolute it needs 23.25-33.12 bits/value; A21H + zlib needs fewer on 4 of 6 series (`results/compression.csv`) |
| SZ3 / SPERR / MGARD | other error-bounded compressors | **not installed** (`pip install sz3` -> no distribution); gap, not a number |
| FPZIP / FPC | floating-point-specific predictors | not measured |

**Findings that matter for the format design.**

1. At *equal raw bits*, A21H codes compress worse than binary32 under zlib (28.56 vs 25.69
   bits/value), because the 2-bit class field breaks byte alignment.
2. At *equal error bound* (`2^-20`), A21H + zlib needs **fewer bits than ZFP 1.0.1 on 4 of 6
   series** (e.g. 20.57 vs 29.11 on the simulation field), and more on 2 (`domain_telemetry`,
   `synthetic_heavy_tail`). Field-splitting recovers another 16 % on telemetry.
3. Binary32 + zlib still wins on the two price series (29.38 and 25.60 bits/value).

So the format's compression story is "competitive with the state of the art at the error bound it
promises", not "better" and not "worse". Both the wins and the losses are in
`results/compression.csv`.

## 4. AI / ML precision

| method | idea | local evidence |
|---|---|---|
| INT8 per-tensor | affine scale from the tensor peak | 8 bits, max abs 0.50 on `market_cents` |
| INT4 per-tensor | 16 levels | 4 bits, max abs 9.1 — unusable without grouping |
| INT8/INT4 per-block (32) | microscaling | 8.25 / 4.25 bits, median error improves up to 7x on heavy tails, not on uniform data |
| FP16 / BF16 | float storage at 16 bits | 4.4e-4 / 3.7e-3 relative |
| FP8 E4M3 / FP4 E2M1 | 8 / 4 bit float | 5.9e-2 / 0.95 relative; saturation at 448 / 6 |
| GPTQ / AWQ / SmoothQuant / bitsandbytes / torchao | weight/activation quantization with calibration | **not implemented, not measured** — no model in this repository |
| A21H as a storage format | no calibration needed | 32 bits, 3.8e-8 relative: 4x the storage of fp16 for ~10^4 better error, but no per-bit advantage |

**Conclusion of the ML audit.** For storage, 16-bit floats win on bits per unit of error; A21H's
value is *exactness at 32 bits*, which is a different requirement. This is a negative result for
"BZT for AI" and it is stated as such in the claims ledger (C13, C14).

## 5. What this audit did not do

* No systematic literature or patent search (`docs/PRIOR_ART_REVIEW.md` documents the plan, not
  the result).
* No GPU, no SIMD, no energy measurement.
* No real-world dataset; all inputs are generated (three domain *shapes*, not measured data).
* No ZFP/SZ3/SPERR/MGARD installation, therefore no compression comparison against the state of
  the art — only against generic codecs.
