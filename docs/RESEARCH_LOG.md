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
