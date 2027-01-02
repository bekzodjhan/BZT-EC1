# Proofs, measurements and open claims

Three categories, kept apart on purpose: **proved**, **measured**, **not proved**.

## Proved

### P1. `decode` is total over the code space

Every one of the 2^32 codes falls into exactly one class (`00`, `01`, `10`, `11`) because the
class field is two bits. Each class has a defined decode rule with no "hole": BODY handles
`E = 0`, `1..254`, and reserves `E = 0xFF` for `+-inf`; both ring classes decode through
`u_of_r`, which is defined for every `r`; `class = 11` is NaN. Verified by sweeping all 2^32
codes in BZT-CE32 v1.4 (`csrc/exhaustive`, stride 1): counters sum to exactly 2^32,
`value_lost = 0`.

### P2. `dyadic(code)` reconstructs the value exactly

*Case BODY, `E >= 1`*: the value is `2^(E-127)(1 + m/2^21) = (2^21 + m) · 2^(E-148)`; the code
returns `(sign, 2^21 + m, 148 - E)`, and for `E > 148` the integer shift keeps it exact.
*Case BODY, `E = 0`*: value is `m · 2^-147`, returned as `(sign, m, 147)`.
*Case ring*: `u` is dyadic by construction (`2^-(g+2)(1 + m/2^16)` or `r/2^22`), so with
`k = log2(denominator)` we have `u = numerator / 2^k`, and `n + u = (n·2^k + numerator)/2^k`.
No rounding occurs in any case.

Measured as well: 3,000 random codes per run reconstruct exactly
(`tests/test_engine_parity.py::test_dyadic_reconstructs_the_value`).

### P3. `ExactSum` is exact

Every finite value is an integer multiple of `2^-k` for some `k`. `ExactSum` stores, for each
`k`, the integer sum of the multiples (`bins[k] += sign·p`). Integer addition is exact, and the
final `value` combines the bins at the largest `k` by shifting, which is exact because shifting
left only multiplies by a power of two. Products are exact by `(pa·pb, ka+kb)`. Therefore no
rounding happens before `value`, and `add_codes` / `mul_codes` round exactly once.

Measured: `tests/test_compute_exact.py` compares against a `Fraction` sum for 3 formats;
`test_long_accumulation_is_exact` checks 10,000 terms; `test_accumulation_keeps_the_tiny_terms`
shows `(1 + 2^-32) - 1 = 2^-32` exactly where binary32 returns 0.

### B1. `p24` (binary32) encode is correctly rounded

> Labelled `B1`, not `P4`: `P4` below is the nearest-code lemma, and `CHANGELOG.md` and
> `CLAIMS_LEDGER.md` C61 both cite `P4` in that sense. This one was also `P4`, which made the
> document ambiguous. It is a proof about the **baseline** format, not about A21H.

The encoder computes `m = round_half_even(|x| · 2^(23-e))` from an exact rational and handles
the carry `m = 2^24` by incrementing `e`. Round-half-to-even on the exact value is the
definition of correct rounding, so no double rounding can occur (no `float` is involved).
Overflow threshold: `2^128 - 2^103`, where round-to-nearest sends the value to infinity.

Measured: relative error ≤ `2^-23` on 600 values; every decoded code re-encodes to a value with
the same or smaller error.

### P4. Nearest-code lemma (proved)

`proofs/nearest_code.md` proves, for every binary64 input in the zone, that the nearest ring code
lies in `{r0 - 1, r0, r0 + 1}` around the encoder's seed. The steps:

1. the seed's coordinate `(d·2^(g+2) - 1)·2^m2` is computed **without rounding** (Sterbenz plus
   power-of-two scaling), so `rint` gives the exact nearest index of the level;
2. level `g`'s band is exactly `[2^-(g+2), 2^-(g+1))` and the exponent computation lands in it, so
   the seed's level is the level containing `d` (the clamps only act outside the grid's reach);
3. no level two or more steps away can hold the nearest point: its closest point is a factor
   `2^m2 = 65536` farther than half a step of the seed's level;
4. the two adjacent levels meet exactly one step apart, so their only points that can win are the
   seed's code neighbours.

`tests/test_proof_lemmas.py` (level adjacency, spacing, side mirror) and `tests/test_proof_cases.py`
(the inequalities and identities of steps 1-4, exact rationals, every level) check the algebra.
Independent empirical checks: every Voronoi cell interior (8,388,608 codes per grid, 0 violations),
brute force against the reference (4 formats, 0 counterexamples), the C selftest (1.6M values).

Limit: the proof is human-checked, not machine-checked (no Lean/Coq), and step 1 assumes IEEE
binary64 semantics.

### P5. Encoding error bounds (proved)

`proofs/error_bound.md` derives the bounds from `spec/a21h14.json` and from P4:

| region | bound | attained at |
|---|---|---|
| `1 <= \|x\| < 128` | `e <= 2^-23`, and `e/\|x\| <= 2^-23` | `\|x\| = 1.5 + 2^-23` |
| `2^-33 <= d < 2^-32` | `e <= 2^-49` | `d = 2^-33` |
| `0 < d < 2^-33` | `e <= 2^-34 + 2^-50` | `d = 2^-34 + 2^-50` |
| `[2^-126, 1) ∪ [128, 2^128)` | `e/\|x\| <= 2^-22` | approached as `\|x\| -> 2^k+` |
| `[2^-148, 2^-126)` | `e <= 2^-148` | `\|x\| = 2^-148` |
| `\|x\| < 2^-148` | `e = \|x\|` | — |
| `\|x\| >= 2^128` | `+-inf`, no finite bound | — |

`d = min(u, 1-u)` is the distance to the nearer integer. The third row is the uncomfortable one:
below the deepest hull band the accuracy degrades to `2^-34` because the nearest code is the exact
integer. The clamp and the `r = 0` convention together cost `2^16` against the `2^-50` that the
deepest grid step alone would give (`2^-34 / 2^-50 = 2^16`; this sentence said `2^15`, which
is the ratio against the `2^-49` row above, not against the grid step). `tests/test_error_bound.py` checks every row and every
sharpness witness.

## Measured but not proved

### M1. `sort_key` is exact value order

`(bucket, +-|v|·2^148)` compared over 20,000 random pairs in BZT-CE32 (0 violations, including
17,498 adjacent pairs binary64 cannot separate) and 20,000 pairs here
(`tests/test_numeric_monotonic.py`). The construction is a proof sketch — every finite value is
a multiple of `2^-148`, so the scaled magnitude is an integer and integer order is value order —
but the `bucket` mapping for specials is checked by test, not by derivation.

### M2. `encode` returns the nearest representable value

Sampled, not proved. The encoder evaluates 12 candidates (BODY, five hull neighbours, five
uniform neighbours) and picks the nearest on exact rationals. The candidate window relies on
`r_of_u` being within one grid step of the true index; measured penalty versus a brute-force
nearest search over the hull grid: **0** on 561 in-zone samples (BZT-CE32 audit). A proof would
require showing the seed's error bound for every `u`, which is not done.

### M3. The hull error bound

`|x - Q(x)| <= d·2^-17` for `d = min(u, 1-u)` is implemented as the bound formula and holds for
every `g` measured (the half-step is `d·2^-17` for all 32 hull levels), but it is not derived
from first principles in this repository.

## Not proved, and stated as conjecture

* **Novelty.** No claim of priority. `docs/RELATED_WORK.md` says exactly what is and is not
  known to be new.
* **Superiority.** No claim that A21H is better than binary32 in general. It is better in
  absolute error inside `[1,128)` and worse outside — both measured.
* **ML usefulness.** The measurement says no (7-27x worse than binary32 on matmul/MLP). That
  is a result about this format, not a theorem about adaptive formats.
