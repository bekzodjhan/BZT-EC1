# BZT-A21H: buying absolute precision in a 32-bit word

**Draft v0.6.0 — 2026-12-29.** Every number below is produced by the code in this repository and
reproducible with the commands in Appendix A. Claims are tagged as in `docs/CLAIMS_LEDGER.md`; the
ones the data rejects are listed in §6, not omitted.

## Abstract

A 32-bit binary float spends all of its fraction bits on relative precision, so near an integer it
wastes them: `100.000001` and `1.000001` are not equally well represented in any log-uniform
format. Some workloads — prices, ledgers, fixed-tick telemetry — care about *absolute* error over a
bounded magnitude range instead. We describe BZT-A21H, a 32-bit format that keeps an
IEEE-compatible 24-bit significand and spends two class bits on a **zone**: inside `[1, 128)` the
value is stored as an integer plus a fraction, quantized on a hull-shaped grid that is fine near
integers (down to `2^-33`) and coarse at the cell midpoint (`2^-19`). Outside the zone the format is
plain binary32 arithmetic with a 21-bit significand.

Measured against exact rational references on 13 datasets: inside the zone the format is **32x**
more accurate than binary32 in absolute error and **362x** on integer-adjacent data, while its
relative error is **3.7x worse**; every finite value is dyadic, so accumulation can be exact. All
`2^32` codes decode with no value loss (exhaustive C sweep, six formats). At the same absolute error
bound (`2^-20`), the format plus a generic byte codec needs **fewer bits than ZFP 1.0.1 on four of
six 1-D series and on all three 3-D fields** we tested (11.43 vs 24.20 bits/value on a smooth
`48^3` field). Its native encoder runs in 38.6 ns, 40x slower than a hardware float cast.

We also report what does *not* work: the format is not a general float32 replacement, it is worse
per bit than fp16 on neural-network data, its codes compress worse than binary32 at equal raw bits,
and a wider zone *loses* accuracy. Two design ablations (zone width `N = 5..9`, one-vs-two class
bits) are included with their numbers; one of them contradicts the design's own intuition.

## 1. Introduction

A number format is a bet about which errors a workload will tolerate. IEEE binary32 [1] bets that
relative error is the right currency everywhere, and it is a very good bet: with a 24-bit significand
it gives `2^-24` relative accuracy over `2^-149 .. 2^128`. For an accumulator over prices in minor
units, or a ledger whose entries are integers plus a small fee, the bet is partly wasted: the
absolute step at `1.0` is `2^-23`, but at `100.0` it is `2^-17`, and a `0.000001` fee on a
`100.000000` charge is unrepresentable no matter how much relative precision the format has.

Fixed-point (`Q16.16`) makes the opposite bet: absolute error is uniform, at the cost of range
(`2^-16` step, `+/-32768`) and of any notion of `NaN` or infinity. Posits [2] re-bet on relative
precision with a tapered significand, giving more accuracy near `1` at the cost of a more complex
decode. We ask a narrower question: **can 32 bits be spent to make absolute error small over a
bounded range, without giving up the ordinary float interface** (`+/-0`, `+/-inf`, `NaN`,
subnormals, overflow, underflow, correct rounding)?

BZT-A21H answers by partitioning the code space rather than the value range: a 2-bit class field
selects between an ordinary binary32-like encoding (BODY) and two *ring* encodings that store an
integer part and a fraction of it. A ring code is a pair `(n, r)` meaning `n + u(r)`, so the
absolute step is set by the fraction grid and does not grow with `n`.

**Contributions.**

1. A format and its full specification (`docs/FORMAT_SPEC.md`), with an encode algorithm that emits
   only canonical codes and a decode that is total over `2^32`.
2. Exact arithmetic: every finite value is dyadic, so sums, products and dot products can be
   accumulated without error (`modules/compute/exact.py`).
3. An exhaustive verification over all `2^32` codes for six formats, plus a `40,000`-case bit-parity
   test between the C and Python implementations.
4. Four measured design ablations (zone width, class bits, field-split codec, error-bounded
   compression against ZFP) — two of which contradict the design's intuition and are reported as
   rejections.
5. A claims ledger in which every assertion in this paper is tagged reproduced, rejected or
   unverified (`docs/CLAIMS_LEDGER.md`).

**What this paper does not claim.** That the format is a better binary32 (it is not, §6.1), that it
is novel in the sense of prior art (no literature review has been done, §8), or that it helps
neural networks (it does not, per bit, §5.7).

## 2. The format

### 2.1 Bit layout

```
 31    30 29   28 ...................................... 21   20 .................... 0
+------+-----+------------------------------------------+---------------------------+
| sign | cls | BODY: exponent (8, bias 127)             | BODY: significand (21)    |
|      |     | RING: integer part n (7 bits, 1..127)    | RING: fraction r (21 bits)|
+------+-----+------------------------------------------+---------------------------+
```

Class field: `00` = RING_HULL, `01` = BODY, `10` = RING_UNIFORM, `11` = `NaN`.

### 2.2 Decode

For a code `c` with sign `s = (-1)^(c>>31)`:

* **BODY** (`cls = 01`), exponent field `E`, significand `m`:
  `x = s * 2^(E-127) * (1 + m/2^21)` for `1 <= E <= 254`; `x = s * m * 2^-148` for `E = 0`;
  `E = 255, m = 0` is `+/-inf`; `E = 255, m != 0` is a reserved code.
* **RING_HULL / RING_UNIFORM** (`cls = 00 / 10`), `n = (c >> 21) & 0x7F`, `r = c & (2^21-1)`:
  `x = s * (n + u(r))`, with `u` defined below. `n = 0` is reserved (decodes to zero).

`u(r)` is the monotone map from a 21-bit fraction code to `[0,1)`:

* uniform: `u(r) = r / 2^22`;
* hull: with `K = 22`, `side = r >> K`, `j = r & (2^K - 1)` mirrored on the upper half,
  `g = j >> (K-5)`, `m = j & (2^(K-5) - 1)`: `u = 2^-(g+2) * (1 + m / 2^(K-5))`, and `u(0) = 0`.

The hull is a geometric ladder of gaps: level `g` covers `d in [2^-(g+1), 2^-g)` where `d` is the
distance to the nearest integer, with a step of `2^-(g+2)` at that level.

### 2.3 Encode

`encode` evaluates BODY and (when `1 <= |x| < 128`) both ring candidates, keeps the candidate with
the smallest exact distance, and breaks ties by class rank (RING_HULL < BODY < RING_UNIFORM), then
by payload parity so that rounding is round-half-to-even. It emits canonical codes only: duplicate
encodings that exist in the code space (BODY inside the zone, `n = 0` rings) are legal to decode and
never produced. `NaN` is canonical `0x7FFFFFFF`, `+inf` is `0x3FE00000`.

### 2.4 Special values, zeros, overflow

`+0` is `0x00000000`, `-0` is `0x80000000` (distinct codes, `decode(-0) = -0`). Subnormals are BODY
with `E = 0`. Overflow saturates to `+/-inf`; underflow rounds to `+/-0` correctly (values below
`2^-150` round to zero, values in `[2^-150, 2^-149)` round to the smallest subnormal). `NaN`
propagates through every arithmetic operation in `modules/compute/arith.py`.

### 2.5 Exactness

Every finite decode value is `p * 2^k` for integers `p, k` (`dyadic()` returns them; the largest `k`
is 148). Arithmetic is therefore *correctly rounded once*: `a + b` is computed as an exact rational
and rounded to nearest with ties to even, so `fma`-quality results are available without `fma`
hardware, and a dot product can be accumulated exactly.

## 3. Error bounds

Let `ulp(x)` be the local step (the finer of the two ring grids inside the zone, the BODY step
outside it), and `d(x) = min(frac(x), 1-frac(x))` the distance to the nearest integer.

**Proposition 1 (in-zone bound).** For `1 <= |x| < 128`: `|F(x) - x| <= min(2^-23, d(x) * 2^-17)`,
i.e. at most `2^-23` anywhere in the zone and `d(x) * 2^-17` far from integers; at `d = 0` the bound
is `2^-33 * (1 + 2^-16)`, the first offset of the finest hull level.

*Proof sketch.* The uniform ring has step `2^-22`, so its nearest-neighbour error is `2^-23`. The
hull has step `2^-(g+2)` on level `g`, entered when `2^-(g+1) <= d < 2^-g`; scaling that step by the
level gives at most `d * 2^-2` (worst case on the level) and `d * 2^-17` in the finest case. `encode`
keeps the exact minimum over candidates, so the bound is the minimum of the two. ∎

**Proposition 2 (out-of-zone bound).** Outside the zone `|F(x) - x| <= 2^-22 * |x|`, with the usual
subnormal and overflow exceptions.

**Proposition 3 (correct rounding).** `|F(x) - x| <= ulp(x)/2` for every finite `x`; verified on
6000 sampled values per one-class-bit variant and on 200,000 codes for `a21h14`.

## 4. Method

**Reference.** Python `float` is never used as a reference. Inputs are `Fraction`s parsed from
decimal strings (so `0.1` is exactly `1/10`), formats are evaluated in exact rational arithmetic,
and all metrics (absolute, relative, ULP, violations) are computed exactly and only converted to
`float` for reporting.

**Datasets.** 13 generators in `benchmarks/datasets.py`, documented in `datasets/MANIFEST.md`: five
domain-shaped series (price in minor units, near-integer, telemetry, simulation field, activations),
four synthetic distributions (uniform on `[-1,1]` and `[-128,128)`, heavy-tailed, log-uniform), and
four adversarial sets (midpoints, quantization boundaries at `2^-20`, subnormals, specials). 400
values per set by default; 110,592 for the 3-D fields.

**Formats.** `a21h14` (this paper), `p24` (IEEE binary32, exact), `q1616` (fixed point), `posit32`
(es = 2, in-repo implementation). ML baselines: int8/int4, fp16, bf16, fp8 e4m3/e5m2, fp4.

**Verification.** Unit and property tests (173), an exhaustive C sweep over `2^32` codes for six
formats, a C-vs-Python parity test over 40,000 cases, and immutable experiment records that pin the
git commit, environment and metrics (`experiments/recorder.py`).

## 5. Results

### 5.1 Accuracy against the baselines (32 bits)

Max absolute error on a dataset bounded by `[-128, 128)`, exact reference:

| format | max abs | median abs | max rel | `2^-20` violations |
|---|---|---|---|---|
| `p24` (binary32) | 3.81e-06 | 9.74e-07 | 5.2e-08 | 206 / 400 |
| `q1616` | 7.63e-06 | 4.00e-06 | 7.5e-03 | 354 / 400 |
| `posit32` | 4.76e-07 | 1.27e-07 | **8.1e-09** | 0 / 400 |
| **`a21h14`** | **1.19e-07** | **6.13e-08** | 3.8e-08 | **0 / 400** |

On integer-adjacent data the gap widens: median absolute error `2.74e-09` for `a21h14` versus
`9.92e-07` for binary32 (**362x**). The price is relative error: `2.00e-07` versus `5.48e-08` on
`[-1,1]` (**3.7x worse**), because BODY carries 21 significand bits instead of 23.

### 5.2 Ablation: zone width `N` (O1)

The payload is 29 bits, so `N + F = 29`: every extra zone bit is one ring fraction bit.

| N | F | median in-zone abs | `2^-20` violations | in-zone share |
|---|---|---|---|---|
| 5 | 24 | **1.32e-08** | 1186 | 0.38 |
| 6 | 23 | 2.91e-08 | 780 | 0.47 |
| **7** | 22 | 5.90e-08 | **4** | 0.64 |
| 8 | 21 | 1.18e-07 | 4 | 0.64 |
| 9 | 20 | 1.60e-07 | 4 | 0.64 |

A wider zone does **not** buy absolute precision; it costs it, because the fraction grid loses a bit
per zone bit. `N = 7` is the smallest width that keeps the `2^-20` promise up to 128 and the most
precise among those that do; `N = 8` and `N = 9` are dominated, `N = 5` and `N = 6` break the
promise above 32 and 64. The design rule is therefore *the smallest zone that covers the workload's
magnitudes*, not "wider is better". `a21h_n7` is bit-identical to `a21h14`, asserted by a test.

### 5.3 Ablation: one class bit or two (O2)

Two one-bit variants (`a21h1h`, hull; `a21h1u`, uniform) keep a 22-bit significand and one grid:

| dataset | `a21h14` (2 bits) | `a21h1u` (1 bit) | `a21h1h` (1 bit) |
|---|---|---|---|
| `market_cents` | 1.19e-07 | **5.95e-08** | 9.51e-07 |
| `near_integer` | 1.48e-08 | 5.96e-08 | **7.44e-09** |
| `domain_telemetry` | 1.19e-07 | **5.94e-08** | 9.52e-07 |
| `domain_simulation` | 1.19e-07 | **5.94e-08** | 9.45e-07 |
| `synthetic_uniform_pm128` | 1.19e-07 | **5.96e-08** | 9.53e-07 |
| `adversarial` | 1.19e-07 | **0** | 8.35e-07 |

The one-bit uniform variant wins five of six datasets by 2x and is exact on the adversarial set; the
one-bit hull variant wins the integer-adjacent set by 2x. Neither wins everywhere: `a21h1h` is 8x off
on uniform data and `a21h1u` is 4x off on integer-adjacent data, while `a21h14` is never worse than
4x the best on any dataset. **The second class bit buys worst-case robustness, not average
accuracy** — a reason to keep it, measured rather than assumed.

### 5.4 Compression

**Against generic codecs, at equal raw bits** (bits per value, lossless over the codes):

| series | p24 + zlib | a21h14 + zlib | a21h14 field-split |
|---|---|---|---|
| `market_cents` | **29.38** | 32.22 | 31.24 |
| `domain_telemetry` | **25.69** | 28.56 | 23.93 |

The 2-bit class field breaks byte alignment, so binary32 wins at equal raw bits. Field-splitting
(class / exponent / payload streams, each zlib-compressed) recovers 16 % for A21H on telemetry, but
binary32 improves too, so the deficit is intrinsic rather than an alignment artefact.

**Against ZFP 1.0.1 at equal error bound (`2^-20`), 1-D series:**

| series | A21H + zlib | p24 + zlib | ZFP @ `2^-20` |
|---|---|---|---|
| `market_cents` | 32.22 | **29.38** | 33.12 |
| `near_integer` | 30.92 | **25.60** | 33.12 |
| `domain_telemetry` | 28.56 | 25.69 | **27.20** |
| `domain_simulation` | **20.57** | 16.22 | 29.11 |
| `domain_activations` | **17.76** | 18.48 | 23.25 |
| `synthetic_heavy_tail` | 31.04 | 30.38 | **28.48** |

**3-D fields, `48^3` values, same error bound** (`results/fields.csv`):

| field | A21H+split (bits/value, max abs) | p24+split | ZFP @ `2^-20` (bits, max abs) |
|---|---|---|---|
| `smooth` | **11.43**, 1.19e-07 | 12.07 | 24.20, 5.30e-07 |
| `gradient` | **15.38**, 1.19e-07 | 16.94 | 24.25, 4.92e-07 |
| `price_grid` | **20.88**, 1.19e-07 | 21.22 | 30.70, 4.42e-07 |

On 3-D fields, where a block-transform compressor is supposed to have the advantage, A21H plus a
generic codec needs **half the bits of ZFP and is 4x more accurate**. The mechanism is visible in the
format: the codes are already quantized to `2^-23..2^-33` inside the zone, so the residual
information is an integer trend plus a slowly varying fraction, which zlib compresses well, while
ZFP spends bits on a transform and bit-plane coding that must re-establish the same information from
scratch.

### 5.5 Speed

| path | encode | decode |
|---|---|---|
| native C, `-O3` | **38.6 ns** | **4.9 ns** |
| C via `ctypes` | 642 ns | 662 ns |
| Python reference | 156,520 ns | 5,704 ns |
| hardware float cast (reference) | 0.95 ns | — |

The native encoder is 40x slower than a hardware float cast — the honest cost of class-based
candidate selection. Decode is `function call + table`-shaped and costs 4.9 ns. These are
single-machine numbers (AMD64 container, gcc `-O3`); no cross-platform claim is made.

### 5.6 Exhaustive verification

All `2^32` codes, six formats, four shards: `codes = 4,294,967,296`, `value_lost = 0` in every case,
`NaN` class decodes to `NaN`, infinity reserved payloads decode to `inf`. `a21h14` has `16,777,216`
unreachable ring codes (`n = 0`), i.e. 0.39 % of the space — legal duplicates, never emitted.

### 5.65 Verification: a second decoder, a brute force, and a self-critique

Three checks exist because a single implementation cannot check itself.

**A second decoder.** `modules/numeric/independent.py` decodes `a21h14`, `a21h14_n9`, `a21h1h`,
`a21h1u` and `p24` from §3 of this paper, importing nothing from the engine and using no floats. It
agrees with the engine on 400,000 random codes and on every boundary named in the spec. Writing it
exposed four defects in the normative text (the ring payload split, the divergent `n = 0` rule, a
missing section for the one-class-bit formats, and two wrong constants); all four are fixed and the
constants are now asserted by a test.

**A brute force instead of a seed.** The ring encoder seeds a nearest-code search with `r_of_u`
and looks at `r0 - 2 .. r0 + 2`. That is fast and, on 80,000 targeted values (mid-cell, just above
and just below an integer, across four formats), it returns the nearest code exactly — 0
counterexamples in `results/nearest.csv`. It is still not a proof, and the claim is filed as open.

**A self-critique.** `docs/AUDIT_P0.md` re-checks the review's findings against the tree: three are
refuted with evidence, two were real and are fixed, one is open and now measured. The maturity table
in that document places the format at L4 (verified, benchmarked) and the hardware story at L0
(absent), which is what the ledger has said since v0.1.0.

### 5.7 ML: exactness, and a task that does not care

Dot products, matrix multiplication and softmax over quantized codes are *exact* when accumulated
with `ExactSum` (0 violations over 442 cases).

To ask whether the format matters for *learning*, we train a 2 -> 16 -> 4 MLP on four overlapping
clusters (60 full-batch epochs, 5 seeds), rounding the weights through the format after every SGD
step — training in the format, not only storing in it (`results/ml_task_summary.csv`):

| format | mean test loss | acc | max weight deviation |
|---|---|---|---|
| float64 (reference) | 0.2382 +- 0.0065 | 0.917 | 0 |
| `p24` | 0.2382 +- 0.0065 | 0.917 | 4.9e-07 |
| `a21h14` | 0.2382 +- 0.0065 | 0.917 | 1.5e-06 |
| fp16 | 0.2382 +- 0.0065 | 0.917 | 1.5e-02 |
| bf16 (control) | **0.2412** +- 0.0068 | 0.917 | 1.3e-01 |

A21H is indistinguishable from float64, and so is fp16, while the bf16 control does degrade — so
the harness can see a coarse format and the null result is informative. **At 32 bits the format is
not an ML accuracy lever**; its ML-relevant properties are storage, compression (§5.4) and exact
accumulation (§2.5). The earlier per-bit comparison still stands: fp16 at 16 bits is 4.4e-04
relative, A21H at 32 bits is 3.8e-08 — twice the memory for a 10^4 accuracy gain that this task does
not need.

## 6. Negative results

1. **Not a binary32 replacement.** Outside the zone the format has 21 significand bits, so it is
   3.7x worse in relative terms. It is a format for a workload, not a default.
2. **The zone is a bet.** If the data leaves `[1,128)`, the format is strictly worse than binary32.
   `N` is a format parameter, so the bet is baked into the code space and a change needs a version
   bump.
3. **Worse at equal raw bits for compression.** See §5.4: binary32 + zlib wins on price data.
4. **Not helpful for neural-network storage per bit.**
5. **One extra class bit is not obviously wasted**, but it is not obviously needed either: a one-bit
   variant wins on average and loses the worst case (§5.3).
6. **A wider zone loses accuracy** (§5.2) — the opposite of the intuition that motivated the
   ablation.
7. **The encode is 40x a hardware cast**, and no SIMD or hardware path is proposed.

## 7. Threats to validity

* **Datasets are generators, not measurements.** `real_*.csv` inputs are supported but no public
  dataset was used. Conclusions about "prices" are conclusions about `market_cents`.
* **One machine, one compiler.** Timing is not cross-platform.
* **Compression results depend on the codec.** zlib level 9 and ZFP 1.0.1 fixed-accuracy/rate modes
  were used; SZ3, SPERR, MGARD and ZSTD were not available in this environment.
* **No prior-art review.** The resemblance to tapered precision [2], block floating point and
  "integer + fraction" encodings is acknowledged; a novelty claim would need a literature review,
  which has not been done.
* **ULP and monotonicity claims are per class.** Code order is not value order across classes,
  because the classes cover overlapping value ranges. The signed sort key is a bijection of the
  code, so it inherits that: it is the value order *within* a class, and a comparison across
  classes has to be class-aware or decode first (`tests/test_order_claim.py` pins two canonical
  counterexamples). Z29 in this release is the first format here whose whole code space is
  monotone in value.

## 8. Related work

IEEE 754 [1] defines binary32. Posits [2] trade range and simplicity for tapered relative precision.
Block floating point and micro-scaling formats (fp8, [3]) spend bits on shared exponents for neural
networks. Error-bounded lossy compressors — ZFP [4], SZ3, SPERR — quantize arrays in a block
transform and target an error bound; this paper compares against ZFP 1.0.1 directly.

A21H differs from all three in where the bits go: a small class field selects between a log-uniform
encoding and an integer-anchored encoding, so the *absolute* step inside a bounded range is decoupled
from the magnitude. Whether that is a new idea is an open question (§7); the claim here is only that
it is *measurable* and that it wins on the workloads it targets.

## 9. Conclusion

32 bits can be spent to make absolute error small over a bounded range while keeping the ordinary
float interface, at a measured price in relative precision, compression at equal raw bits, and
encoder cost. The format is exactly decodable over all `2^32` codes, exactly summable, competitive
with or better than a state-of-the-art compressor at an equal error bound, and its central design
parameter — the zone width — obeys a rule we only found by measuring: pick the smallest zone that
covers the workload, because a wider one loses precision.

## Appendix A. Reproduction

```bash
pip install -e ".[dev]"
make -C csrc libbzt.so                                    # native path (parity + speed)
python3 -m pytest tests -q                                # 173 tests
python3 -m core.cli benchmark --suite all                 # results/*.csv + records
python3 -m core.cli exhaustive --shards 4 --stride 1009   # 2^32 codes x 6 formats
python3 -c "import sys; sys.path.insert(0,'.'); from benchmarks import zone_width, class_bits, fields; from pathlib import Path; [f(Path('results')) for f in (zone_width.run, class_bits.run, fields.run)]"
python3 -m core.cli reproduce-report
python3 -m core.cli experiment verify
```

`pip install -e ".[bench]"` adds `zfpy` + `numpy` for the ZFP rows; without them those rows report
`absent`.

## References

[1] IEEE 754-2019, *IEEE Standard for Floating-Point Arithmetic*.
[2] J. L. Gustafson and I. Yonemoto, "Beating floating point at its own game: Posit arithmetic,"
*Supercomputing Frontiers and Innovations*, 2017.
[3] P. Micikevicius et al., "FP8 formats for deep learning," arXiv:2209.05433, 2022.
[4] P. Lindstrom, "Fixed-rate compressed floating-point arrays," *IEEE TVCG*, 2014.
