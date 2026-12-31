# Known limitations

What this system must not be used for, and what it does not know. Each line is a limit, not a
todo — the todos live in `docs/ROADMAP.md`.

## Numeric

1. **A21H is not a general float.** Outside `[1,128)` its relative error is 4x worse than
   binary32 (`results/accuracy.csv`, `synthetic_uniform_pm1`). Do not use it as a drop-in
   replacement for `float`.
2. **The 21-bit significand is a real loss.** At `1e30`, one ULP is 4x binary32's. The format is
   for prices and ledgers, not for physics.
3. **Values in `(0,1)` get binary32-class relative precision**, not the zone's absolute
   precision: `encode(0.999999)` returns a BODY code (F-EC1-01). This is a deliberate choice, but
   it means the zone advantage starts at 1.
4. **The finest offset `2^-33` from an integer is not representable** (F-EC1-06): `r = 0` is
   reserved for the exact integer. The smallest offset is `2^-33(1+2^-16)`.
5. **`n = 0` ring codes are unreachable by `encode`** — measured exactly by the exhaustive sweep:
   16,777,216 codes, 0.39 % of the space (F-EC1-01).
5a. **The zone width is a compile-time format parameter.** `N = 7` covers magnitudes below 128; a
   workload with larger values needs a different `N` and therefore a different format version
   (`docs/FORMAT_SPEC.md`, "Choosing the zone width").

## Verification and implementations

5b. **The C path takes a `double`, so it cannot round-trip every code.** The ring grid is finer than
   a double near the top of the zone (|x| in [64,128) with a 2^-49 step needs 56 bits). Measured on
   random codes: 1.2 % of `a21h14`, 1.1 % of `a21h14_n9`, 3.0 % of `a21h1h` codes come back one
   format ULP away after `decode → encode` in C. The Python path keeps a `Fraction` and is exact.
   An exact C API would need a 64-bit-mantissa path or a rational pair.
5c. **The ±2 ring window is measured, not proved.** 23.6 million Voronoi cell interiors (all cells,
   one representative cell per grid, three points each) show a worst seed offset of 1 against a
   window of ±2 (`results/ring_window.csv`). A seed jump between the sampled interior fractions is
   not excluded by this measurement.
5d. **No SZ3 / MGARD / SPERR baseline.** `pip download sz3`, `mgard`, `sperr` all return "No matching
   distribution found"; no source build was attempted. ZFP is the only real compression baseline
   here, and no numbers are claimed for the others.
5e. **The independent encoder exists for four formats only** (`a21h14`, `a21h14_n9`, `a21h1h`,
   `a21h1u`). `p24`, `q1616` and `posit32` have no second implementation.

## Compute

6. **Exact accumulation is exact only for dyadic formats.** `posit32` is not dyadic; it has no
   `dyadic()` and `ExactSum` refuses its codes with `UnsupportedValue`.
7. **`ExactSum` memory grows with the number of distinct exponents** (bounded by ~50 here, but a
   pathological stream of 2^-k values would grow it).
8. **`add_codes`/`mul_codes` round once, but they are not IEEE-exception-compliant**: there are no
   flags, no traps, no directed rounding modes.

## Compression

9. **No BZT codec ships.** `bzt-p` and `bzt-2l` are declared unavailable; the codecs here
   (Gorilla, BFP, zlib) are baselines, not contributions.
10. **A21H codes compress worse than binary32 codes** under zlib (28.56 vs 25.69 bits/value). If
    your pipeline stores compressed codes, the accuracy gain is partly paid back.
11. **Gorilla XOR does not help on noisy float series** (33.0 bits/value vs 32 raw). It is a
    baseline that lost, kept in the results on purpose.
12. **ZFP 1.0.1 is measured; SZ3, SPERR and MGARD are not** (not installable here). Any claim
    about those three is unsupported. ZFP is measured on six 400-600 element 1-D series and on
    three synthetic `48^3` fields; real instrument data at scale is still missing.

## AI

13. **No model was run.** `ai_precision` contains quantizers, not a training or inference
    pipeline. There is no perplexity, no task score, no latency on a real model.
14. **The ML conclusion is negative and narrow**: at equal bits, fp16/bf16/int8 beat A21H on
    error per bit (`results/quant.csv`). Do not cite this repository for "BZT for AI".
15. **GPTQ/AWQ/SmoothQuant/bitsandbytes/torchao are not implemented**, so the comparison is
    against *simple* quantizers only.

## Measurement

16. **One machine.** All timings come from one CPU (AMD EPYC 9B14, 4 cores) and one CPython
    (3.13.15). No cross-machine, cross-compiler or CI-variance data.
17. **No energy measurement.** No joules/op is claimed anywhere.
18. **No GPU, no SIMD.** The native path is scalar C. The Z arithmetic in `csrc/zarith.c` is a
    12-limb (768-bit) fixed-point accumulator with a branch per product; a production format would
    fuse the split into the loop and keep the accumulator in registers.
19. **No real-world dataset.** The three `domain_*` sets are generated shapes, not measured data.
20. **Python timings include interpreter overhead**; the ctypes native row includes a ~600 ns
    call overhead, so 642 ns is *not* the encoder's cost (38.6 ns is, measured in C).
21. **Latency percentiles (p50/p95/p99) are per-value timings of single encodes**, so they are
    quantised by the timer and should be read as a shape, not as a precise distribution.

## Correctness scope

22. **The exhaustive 2^32 sweep is not in this repository** (F-EC1-04); 200,000 codes per format
    are sampled, and the sweep is cited from BZT-CE32.
23. **`encode` being nearest is measured, not proved** (`docs/PROOFS.md` M2).
24. **The hull error bound is implemented and measured, not derived** (`docs/PROOFS.md` M3).
25. **No formal verification** (no Coq/Lean/F* model of the encoder).
26. **No independent external review** of any claim in this repository.
27. **The C arithmetic is a re-implementation, not an independent one.** `csrc/zarith.c` was written
    from `modules/numeric/zfamily.py`, so a shared misreading of `docs/FORMAT_SPEC.md` would show up
    as agreement, not as a test failure. Only the *codec* has an independent decoder written from
    the spec (`docs/PAPER.md` §8). Read `test_c_zarith.py` as evidence that the two agree, not that
    either is right.
28. **Fused multiply-add is defined (v0.20.0) and measured to be the wrong tool for accumulation.**
    `fma` is correctly rounded (≤ 0.5 ulp, C and Python, `tests/test_fma.py`), but in a 2,000-step
    loop it produces exactly the same total as `mul`+`add`; `sum`/`dot` is 63× closer to the exact
    value on the same loop. Use `fma` for a scalar cancellation, not for a running sum.

## Safety

29. **Do not use a lossy codec or a quantizer in a safety-critical decision** without domain
    validation; the error bound is a number, not a guarantee about your downstream task.
30. **Do not treat the MIT licence as an endorsement** by MIT or anyone else.

## 6. Encoder speed: what is left

`make -C csrc profile` splits the native encoder by input region. After the v0.9.3 fused pass:
in-zone 38.4 ns, cents 39.6 ns, integers 14.7 ns, hull-only 5.8 ns, out-of-zone 12.6 ns.
The window cut (+-2 -> +-1) changed nothing measurable; do not re-run that experiment.

The remaining in-zone cost is the ring level computation itself (`floor`, exponent extraction,
two `rint`s, the `g` clamp chain) plus two candidate evaluations. A further gain needs a
branch-free formulation of the level index — a research task, not a cleanup.

## 7. Tried and rejected (so it is not retried)

- **Branch-free level index.** Replacing the `d >= 0.5` special case with an unconditional
  exponent extraction and two clamps (the `d >= 0.5` case yields a negative index that the clamp
  turns into level 0) is correct — parity and tie-hunt pass — but the profile does not move:
  in-zone 38.54 vs 38.44 ns, and run-to-run variance is ~4%. Reverted; the branch stays because
  it documents the case it handles.
- **±2 → ±1 window** (v0.9.2): no native change at all, 2% on the Python reference.
- **Closed-form ring inverse** (`r_nearest`): 38% of values disagreed with brute force because
  the inverse was built in the `j` space and missed the other half of the cell at `u = 0.5`.
  The window already is the closed form here — value adjacency equals code adjacency inside a
  side, so a correct seed still needs its neighbours.
