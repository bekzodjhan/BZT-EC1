# Research opportunities

Each entry follows the brief's template (§6): problem, prior art, difference, hypothesis,
algorithm, mathematical model, proof status, benchmark plan, and a rejection criterion written
*before* the experiment.

---

## O1 — Zone width: is `N = 7` optimal?

**Problem** The absolute-error zone is `[1, 2^N)`. `N` trades zone width against significand
bits (E + M + N + 2 = 32). `N = 7` was chosen, not derived.

**Prior art** Tapered/adaptive formats vary precision with magnitude; none of the ones we know
fixes a zone width as a parameter (see `PRIOR_ART_REVIEW.md`, unverified).

**Difference** The zone is *absolute*: the error bound is `2^-23` regardless of magnitude inside
it, which is what a price ledger needs.

**Hypothesis** For price-like data, `N = 7` is within 1.2x of the best `N` on both max absolute
error and median absolute error, and no `N` wins on both error and encode time.

**Algorithm** `N ∈ {5,6,7,8}` with `M = 28 - N - 2` (E fixed at 8): `a21h14` is `N = 7`,
`a21h14_n9` is `N = 9`.

**Model** Inside the zone the error is bounded by `min(2^-23, d·2^-(M-4))`; outside it is
`2^-(M+1)` relative. Larger `N` = wider zone, smaller `M` = worse relative error outside.

**Proof status** none — this is an empirical question.

**Benchmark** `results/accuracy.csv` for each `N` on all 13 datasets, same machine, same code.

**Rejection criterion** if some `N` dominates 7 on both max absolute error and encode time across
the price-like datasets, the hypothesis is rejected and `N` changes.

**Status** **measured — hypothesis rejected, decision rule found.**

`benchmarks/zone_width.py` (`results/zone_width.csv`) runs `N = 5..9` with `F = 29 - N` on all 13
datasets. The numbers:

| N | F | median in-zone abs | worst out-of-zone rel | `2^-20` violations | in-zone share |
|---|---|---|---|---|---|
| 5 | 24 | **1.32e-08** | 1.31e-07 | 1186 | 0.38 |
| 6 | 23 | 2.91e-08 | 1.31e-07 | 780 | 0.47 |
| **7** | 22 | 5.90e-08 | 1.31e-07 | **4** | 0.64 |
| 8 | 21 | 1.18e-07 | 1.31e-07 | 4 | 0.64 |
| 9 | 20 | 1.60e-07 | 1.31e-07 | 4 | 0.64 |

The hypothesis ("`N = 7` within 1.2x of the best `N` on both axes") is **rejected**: `N = 5` is
4.5x more precise *inside* its zone and identical outside it, and `N = 9` is 2.7x less precise
inside. What the table does support is a different, defensible rule:

> **Choose the smallest `N` whose zone covers the workload's magnitudes, because in-zone precision
> falls as `N` grows and out-of-zone precision does not depend on `N` at all.**

For a price ledger bounded by 128, that rule gives `N = 7`, and it is the only width in the table
that both keeps the promise (4 violations, all on values above 128) and is Pareto-optimal on
in-zone precision. `N = 8` and `N = 9` are dominated: same promise, worse precision.
`N = 5`/`N = 6` are dominated in the other direction: better precision, broken promise.
`a21h14_n9` (E = 10) is a *different* trade — range, not zone — and stays experimental.

---

## O2 — Does the 2-bit class field pay for itself?

**Problem** Two class bits cost 2 significand bits (21 instead of 23 in BODY). A 1-bit class
field (BODY vs ring) would give 22 significand bits but only one ring grid.

**Hypothesis** On near-integer data the two-grid design wins by more than 2x; on uniform data it
loses by at most 2x. If the 1-bit variant wins on both, the 2-bit field is not justified.

**Model** With one grid, either the hull (fine near integers, coarse elsewhere) or the uniform
grid (2^-23 everywhere) must be dropped. Dropping the uniform grid loses ~2^10 on values near
`n + 0.5`; dropping the hull loses the near-integer advantage (C2).

**Rejection criterion** a 1-bit variant that beats `a21h14` on max absolute error for
`near_integer` *and* `synthetic_uniform_pm128` at equal or better encode time.

**Status** open. Implementing the variant is ~150 lines in `modules/numeric/` plus a registry
entry; the measurement is free once it exists.

---

## O3 — Can the encoder be made cheap without losing exactness?

**Problem** The Python encoder evaluates 12 candidates with exact rationals: 156 us/value. The C
version does 38.6 ns, i.e. the algorithm is fine and the language is the problem.

**Hypothesis** A vectorised integer encoder (fixed-point candidate evaluation with a 64-bit
guard) reproduces the same codes for every input and runs in <5 ns/value.

**Model** Candidate distances are of the form `|a - c|` where both are dyadic; comparing them
needs ~2 extra mantissa bits, which a 64-bit integer has for the in-zone case.

**Rejection criterion** any input where the fast encoder's code differs from the reference.

**Status** open. The C reference already exists; a SIMD version does not.

---

## O4 — Condition number and dot-product error

**Problem** The brief asks for forward/backward error and stability. This repository measures
error on values, not on *problems*.

**Hypothesis** For a dot product with condition number `kappa`, the relative error of the exact
accumulator is 0 (by construction), and of binary32 accumulation is `O(n·u·kappa)`.

**Benchmark plan** random matrices with controlled `kappa` (constructed via known singular
values), compare `ExactSum`, naive binary32, pairwise binary32 and Kahan.

**Rejection criterion** if `ExactSum` shows non-zero error, the exactness proof (P3) is wrong.

**Status** open; the exactness proof makes the outcome predictable, which is exactly why it is
worth measuring — it tests the proof.

---

## O5 — A codec that exploits the A21H code structure

**Problem** A21H codes compress 11 % worse than binary32 under zlib (28.56 vs 25.69 bits/value),
because the class bits break alignment. A codec that splits class/exponent/payload into separate
streams could recover it.

**Hypothesis** Stream-splitting plus zlib beats binary32+zlib by at least 10 % on price data,
because the exponent stream becomes almost constant inside the zone.

**Model** Entropy of the class stream is <0.7 bits/value on in-zone data (80 % class 00, 19 %
class 10, measured in BZT-CE32); the payload stream is the bulk.

**Rejection criterion** fewer bits/value than `p24 + zlib` on `market_cents` and
`domain_telemetry`, lossless, verified by round-trip.

**Status** **measured — hypothesis rejected.** `compression/split.py` splits both formats into
their fields and zlib-compresses each stream (`results/compression.csv`, codec `split`):

| series | p24 + zlib | a21h14 + zlib | p24 split | a21h14 split |
|---|---|---|---|---|
| `market_cents` | 29.38 | 32.22 | **26.48** | 31.24 |
| `domain_telemetry` | 25.69 | 28.56 | **23.51** | 23.93 |
| `near_integer` | 25.60 | 30.92 | **24.34** | 29.92 |
| `domain_activations` | 18.48 | 17.76 | 19.96 | **19.29** |

Splitting is worth 16 % to A21H on telemetry (28.56 → 23.93) and 3 % on price data, so the
alignment effect is real — but binary32 gains as much or more, so the deficit is **intrinsic**,
not an artefact. A21H wins only on `domain_activations`. The idea is kept in the repository as a
measured negative result rather than dropped.

---

## O6 — Is the `n = 0` ring redundancy removable?

**Problem** 0.4 % of codes (ring class with `n = 0`) are unreachable by `encode`
(F-EC1-01). Removing them would make `encode ∘ decode` the identity and free code space.

**Hypothesis** The 8.4 M codes can be reassigned to extend the hull grid to smaller `d` (deeper
`g`), improving near-integer accuracy by ~2x with no loss elsewhere.

**Model** The hull grid has 32 levels; `n = 0` ring codes are 2 × 2^22 codes, enough for 2 extra
levels per sign if the layout is changed. That is a format version bump (v1.5), not a patch.

**Rejection criterion** any value in `[1,128)` whose error increases.

**Status** open; needs a specification change and a migration note.

---

## O7 — Compression against the state of the art

**Problem** No ZFP/SZ3/SPERR/MGARD comparison exists, so BZT-P/2L cannot be judged.

**Hypothesis** (about the author's codecs, not this repository) unknown — deliberately.

**Plan** install the four codecs, feed the same three domain-shaped arrays with the same absolute
error bound, measure bits/value, throughput and peak RAM.

**Rejection criterion** a BZT codec that does not beat the best baseline at equal error is
archived, not shipped.

**Status** blocked on installation and on the codecs being ported; the module entries stay
`unavailable` until then.

---

## O8 — Energy per operation

**Problem** The brief asks for joules/op. No meter is available here.

**Plan** measure with `perf stat -e power/energy-pkg/` on a machine that exposes RAPL, and report
joules per 1e9 operations for encode, decode and dot.

**Rejection criterion** if the run-to-run variance exceeds 20 %, report the range and claim
nothing.

**Status** blocked (no RAPL access in this environment). No energy claim is made anywhere.
