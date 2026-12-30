# Research log

Format: date, commit, what was done, what was observed, what is next.

## 2026-12-29 — session 1: bootstrap the ecosystem

**Commit** initial commit of this repository (v0.1.0)

**Goal** create BZT-EC1 as a working ecosystem around the verified BZT-A21H v1.4 format:
one API, one registry, one test suite, one benchmark protocol.

**Done**

1. Read the source repositories and pinned their heads:
   * `Bekzodjon-Teoriyasi` @ `33be2594` (2026-12-27) — `bench/`, `bztp/` (BZT-P), `bztx/`,
     `codecs/`, `data/`
   * `Bekzodjon-BZT-X-QDI` @ `dcba2590` (2026-12-27) — `bztqdi/` (12 modules), `experiments/`,
     `proofs/`, `docs/`
   * `BZT-CE32-bit21-bit24` @ `4c8f8d4` (2026-12-29) — the v1.4 numeric core
2. Ported the numeric engine (`reference.py`, `a21.py`, `v14.py`, `posit.py`) and wrapped it in
   the `Format` contract.
3. Wrote `core/` (contract, registry, metrics, CLI), `modules/compute/` (exact accumulation),
   and declared the compression/AI gaps.
4. Wrote 100 tests across unit, property, exhaustive-sample, fuzz, parity, regression and CLI.
5. Wrote the benchmark protocol, datasets and report builder; produced `results/`.

**Observed (bugs found by the new tests, in order of discovery)**

* `p24` overflow threshold was `1.5 * (2^24 - 1) * 2^103` instead of `2^128 - 2^103`: values
  above `2.55e38` became infinity. Caught by the round-trip property test; fixed.
* `loguniform` dataset generator raised `10` to a random power up to `10^7`, producing
  ten-million-digit integers; the benchmark appeared to hang. Fixed to a 7-digit mantissa.
* `ExactSum` tracked infinities in one signed counter, so `+inf + -inf` returned `+inf`
  instead of NaN. Caught by `test_special_values_propagate`; fixed with two counters.
* The idempotence test failed for `a21h14_n9`; the cause was the `n = 0` ring redundancy
  (F-EC1-01), not an encoder bug. The test now states the true invariant.
* A test of the tie-break rule was wrong: the midpoint of two uniform-ring codes is *exactly
  representable* on the hull grid, so no tie occurs. The real tie is outside the zone, where
  only BODY exists (`128` and `128 + 2^-14`). Test rewritten.

**Numbers** 100 tests pass; accuracy and speed tables in `docs/RESULTS.md`.

**Next**

1. Port the C kernel and wire it into `test --all` (P6).
2. Ask the geometry question properly: zone width `N` in `{5,6,7,8}`, 1-bit vs 2-bit class
   field, `a21h14_n9` measured on the same tables (P7).
3. Decide F-EC1-01 for the next format version (drop `n = 0` ring codes?).
4. Add fp16 / bfloat16 / tf32 baselines before making any ML statement.

---

## 2026-12-29 — v0.3.0 .. v0.7.0 (C implementation, four ablations, paper)

**Goal** Close the four questions the ledger had left open, then write the paper from the numbers.

**Order of work**

1. **v0.3.0** Ported `csrc/exhaustive.c` into the repo: `bzt-ec1 exhaustive` shards all `2^32` codes
   for six formats. `value_lost = 0` everywhere (F-EC1-04 closed). Then the zone-width ablation
   (`a21h_n5..n9`) and the field-split codec.
2. **v0.4.0** Installed ZFP 1.0.1 (`zfpy`) and measured it against A21H at *equal error*, not equal
   bits — the comparison the earlier text had been missing.
3. **v0.5.0** One-class-bit variants (`a21h1h`, `a21h1u`) with 22-bit significands.
4. **v0.6.0** Paper draft plus three `48^3` fields.
5. **v0.7.0** A task-level ML experiment: train a tiny MLP with in-loop quantization, with a bf16
   control to prove the harness has power.

**Observed (design intuitions that the data rejected)**

* **A wider zone is worse.** `N + F = 29`, so every zone bit costs a fraction bit; `N = 5` is 4.5x
  more precise in-zone than `N = 9` but breaks the `2^-20` promise above 32.
* **The second class bit is not obviously needed.** `a21h1u` beats `a21h14` on five of six datasets
  by 2x. It is kept only because each one-bit variant has a 4-8x failure mode and `a21h14` has none —
  a worst-case argument, not an average one.
* **The compression deficit at equal raw bits is intrinsic.** Field-splitting recovers 16 % for A21H
  on telemetry, but binary32 gains too.
* **ZFP loses on 3-D fields at equal error.** 11.43 vs 24.20 bits/value on `smooth`, with 4x lower
  error — the advantage is not a small-array artefact after all.
* **The format does not change a small MLP's accuracy.** bf16 does, so the null result is real.

**Bugs found by the new work**

* BODY significand rounding in the one-bit variants (implicit leading bit not removed): `0.999999`
  became `1.999998`. Only the 4000-value correct-rounding sweep saw it.
* `ulp()` was variant-blind: a hull-only format reported the uniform grid's step, so 3183 of 4000
  values looked like >0.5 ULP errors.
* `benchmark --suite fields` was in `SUITES` but not wired; the field suite also required numpy,
  which CI does not have — the generator is now pure Python.
* The experiment recorder wrote `inconclusive` for the new suites until hypotheses and verdict rules
  existed.

**Numbers** 180 tests; seven experiment records (`bzt-ec1 experiment verify` → complete); six result
tables plus `REPORT.md`.

**Next**

1. Write the paper (§ structure exists in `docs/PAPER.md`; prose and figures pending).
2. Prior-art review (blocked: the search API quota is exhausted; no novelty claim until it exists).
3. Exhaustive sweep for the one-bit formats — the C codec does not implement them yet.
4. Transformer-level ML and cross-machine timing (both need resources this environment lacks).
