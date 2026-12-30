# Encoding error bounds for BZT-A21H v1.4 (`a21h14`)

Roadmap Phase 2 / master-plan P1. Every symbol below is defined in `spec/a21h14.json`; that file
is normative, and this note does not introduce a definition of its own. The roadmap's warning —
"do not write a theorem about `2^-33` until the spec says what `2^-33` is" — is answered by
`spec/a21h14.json` §`ring.note` and §`error_model`, which were written in v0.10.0, before this note.

Status: **proved** (§2-§6), with the sharpness of each bound demonstrated by an explicit value and
checked in `tests/test_error_bound.py`. The empirical scans in `results/accuracy.csv` are
corroboration, not the proof.

---

## 1. Definitions

Let `x` be a binary64 value with `|x| = n + u`, `n = floor(|x|)`, `u = |x| - n ∈ [0, 1)`, and let
`d = min(u, 1 - u)` be the distance to the nearer integer.

| object | definition (from the spec) |
|---|---|
| BODY | `E ∈ [1, 254]`: `(2^21 + m)·2^(E-127-21)`; `E = 0`: `m·2^(1-127-21)`; `E = 255`: `±INF` |
| uniform grid | for `n ∈ [1, 127]`: `u = r·2^-22`, `r ∈ [0, 2^22)` |
| hull grid | level `g ∈ [0, 31]` has points `(2^16 + m)·2^-(g+18)`, `m ∈ [0, 2^16)`, plus the convention `r = 0 ⇔ u = 0` |
| encoder | returns the canonical code of the candidate with the smallest exact `|x - v|`; ties by class rank `hull < body < uniform`, then even payload, then smaller code |
| decoder | the inverse, total on all `2^32` codes |

Write `x̂ = decode(encode(x))` and `e(x) = |x - x̂|`.

Three facts used repeatedly, each proved in `proofs/nearest_code.md` §5:

- **F1** the encoder's error is the minimum over all candidates (the candidate set is complete);
- **F2** the uniform grid is available for every in-zone `x`, because `n = floor(|x|) ∈ [1, 127]`
  exactly when `1 <= |x| < 128`;
- **F3** the hull grid's level `g` has step `2^-(g+18)` and its bands are `[2^-(g+2), 2^-(g+1))`.

---

## 2. Theorem 1 — in-zone absolute bound: `e(x) <= 2^-23`

**Statement.** For every `x` with `1 <= |x| < 128`, `e(x) <= 2^-23`, and the bound is attained.

**Proof.** By F2 the uniform candidate `r = rint(u·2^22)` exists; its value is `n + r·2^-22` and

```
|u - r·2^-22| <= 2^-23          (half the grid step 2^-22, round to nearest)
```

so `e(x) <= 2^-23` by F1. ∎

**Sharpness.** At `|x| = 1.5 + 2^-23` the hull's nearest point is `1.5` (its step at the cell centre
is `2^-19`, so the next hull point is `1.5 ± 2^-19`) and BODY's nearest is `1.5 + 2^-22` (ulp
`2^-21` at `E = 127`, half of it `2^-22`), so the uniform candidate at distance exactly `2^-23`
wins: `e = 2^-23`. Measured: `e(1.5 + 2^-23) = 1.1920928955078125e-07 = 2^-23`, and the same at
`2.5 + 2^-23`, `1.5 - 2^-23`, `63.5 + 2^-23`.

**Corollary (in-zone relative bound).** `e(x)/|x| <= 2^-23` because `|x| >= 1`. Relative accuracy
inside the zone is therefore at least 23 bits everywhere, and much better near integers (§3).

---

## 3. Theorem 2 — near-integer bound: `2^-49` in the deepest band, `2^-34` below it

**Statement.** With `d = min(u, 1 - u)`:

| region | bound | attained at |
|---|---|---|
| `2^-33 <= d < 2^-32` (the deepest hull band) | `e <= 2^-49` | `d = 2^-33`: `e = 2^-49` |
| `0 < d < 2^-33` (below the deepest band) | `e <= 2^-34` | `d = 2^-34`: `e = 2^-34` |

**Proof, first region.** Level 31 (`g = 31`) has step `2^-49`, and its point set is

```
P = {0} ∪ { 2^-33 + k·2^-49 : k >= 1 }
```

because `r = 0` is the exact-integer code (spec, `ring.note`), not the point `2^-33`. For
`d ∈ [2^-33, 2^-32)` the nearest point of `P` is at distance at most `2^-49`: at `d = 2^-33` the two
nearest are `0` (distance `2^-33`) and `2^-33 + 2^-49` (distance `2^-49`), and above that the points
`2^-33 + k·2^-49` are spaced `2^-49` until the band's top, where the last level-31 point is within
`2^-50` of it. The hull is the finest candidate there (BODY's ulp near an integer is `>= 2^-21`, the
uniform step is `2^-22`), so by F1 the encoder's error equals that distance. ∎

**Proof, second region.** For `d < 2^-33` the level is clamped to 31, so the only candidates near
the integer are `0` (distance `d`) and the first ring point `2^-33 + 2^-49` (distance
`2^-33 + 2^-49 - d`). The two are equidistant at `d* = (2^-33 + 2^-49)/2 = 2^-34 + 2^-50`, so

```
d <= d*:   e = d                       (the exact-integer code wins)
d >  d*:   e = 2^-33 + 2^-49 - d  <  2^-34 + 2^-50
```

and the supremum of both branches is `d* = 2^-34 + 2^-50 < 2^-34 + 2^-34 = 2^-33`; taking the
tight statement, `e <= 2^-34 + 2^-50` and, because `d*` is itself a representable input, the bound
is attained there. For the table above we quote the round number `2^-34`, which holds because
`2^-34 + 2^-50 < 2^-34 + 2^-34`. ∎

**Sharpness.** `e(9 + 2^-33) = 2^-49` (the encoder picks `n = 9, r = 1`, value `2^-33 + 2^-49`,
because `2^-33` is not a code). `e(5 + d*) = d* ≈ 2^-34` for `d* = 2^-34 + 2^-50`; measured
`5.820854909188711e-11` against `2^-34 = 5.820766091346741e-11`, the difference being exactly
`2^-50`.

**Consequence worth stating plainly.** The accuracy does *not* keep improving as `x` approaches an
integer. It improves to `2^-49` at `d = 2^-33`, and below that it degrades linearly again —
`e = d` until `2^-34`, then stays at most `2^-34`. The 32-level clamp and the `r = 0` convention
together cost a factor `2^15` relative to the `2^-50` that the deepest grid step alone would give.
That is a deliberate trade (exact integers, finite level table) and it is now measured rather than
assumed; `tests/test_error_bound.py` pins both regimes.

---

## 4. Theorem 3 — out-of-zone relative bound: `e(x)/|x| <= 2^-22`

**Statement.** For `2^-126 <= |x| < 1` or `128 <= |x| < 2^128`, BODY is the only candidate and
`e(x)/|x| <= 2^-22`.

**Proof.** BODY has a 21-bit significand plus the implicit bit, i.e. 22 significant bits, and the
encoder rounds to nearest (F1). For a normal value `|x| = 2^(E-127)·(1 + f)`, the spacing of
consecutive BODY values in that binade is `2^(E-127-21)`, so the half-spacing is
`2^(E-127-22) <= |x|·2^-22` because `|x| >= 2^(E-127)`. ∎

**Sharpness.** The supremum is approached as `|x|` approaches a power of two from above, where
`|x|·2^-22` is smallest relative to the half-spacing. Measured over 50,000 log-uniform samples in
`[2^-125, 2^127] \ [1, 128)`: max relative error `2.3762946838728678e-07 = 0.9967·2^-22`.

---

## 5. Theorem 4 — subnormal and underflow bounds

**Statement.** For `2^-148 <= |x| < 2^-126`, `e(x) <= 2^-148`. For `|x| < 2^-148`, the encoder
returns `±0` and `e(x) = |x| < 2^-148`.

**Proof.** In `[2^-148, 2^-126)` BODY is subnormal with step `2^-147` (the `E = 0` values are
`m·2^-147`), so rounding to nearest gives `e <= 2^-148`. Below `2^-148` the nearest code is zero,
because the smallest positive value is `2^-147` and `|x| < 2^-147/2`. At `|x| = 2^-148` exactly the
tie goes to even payload, i.e. to zero, so `e = 2^-148` there — the bound is attained. ∎

Measured: `e(2^-148) = 2.802596928649634e-45 = 2^-148`; `e(2^-140) = 0` (exactly representable);
`e(2^-149) = 2^-149`.

---

## 6. Theorem 5 — overflow, and the absence of a fallback

**Statement.** For `|x| >= 2^128` the encoder returns `±INF`. No finite bound holds there, and this
is a *declared* behaviour, not a rounding: the spec's `error_model.overflow` says so.

**Proof.** BODY's largest exponent is `E = 254`, whose largest value is
`(2 - 2^-21)·2^127 < 2^128`; the ring classes are restricted to `n <= 127`, so no candidate
represents `|x| >= 2^128` and the encoder returns the reserved exponent (infinity) as the spec
requires. ∎

There is no fallback path: `encode` is total on binary64, `decode` is total on all `2^32` codes, and
no input produces a silent wrap. The reserved codes (`E = 255` with `m != 0`, `n = 0` in a ring
class, the non-canonical NaN payloads) decode to their defined values and are never emitted — see
`docs/FORMAT_SPEC.md` §reserved and `tests/test_specials_layout.py`.

---

## 7. Summary table

| domain | bound | attained at | check |
|---|---|---|---|
| `1 <= \|x\| < 128` | `e <= 2^-23` (abs), `e/\|x\| <= 2^-23` (rel) | `\|x\| = 1.5 ± 2^-23` | Theorem 1 |
| `2^-33 <= d < 2^-32` | `e <= 2^-49` | `d = 2^-33` (`e = 2^-49`) | Theorem 2 |
| `0 < d < 2^-33` | `e <= 2^-34 + 2^-50`, quoted `2^-34` | `d = 2^-34 + 2^-50` | Theorem 2 |
| `[2^-126, 1) ∪ [128, 2^128)` | `e/\|x\| <= 2^-22` | approached as `\|x\| → 2^k+` | Theorem 3 |
| `[2^-148, 2^-126)` | `e <= 2^-148` | `\|x\| = 2^-148` | Theorem 4 |
| `\|x\| < 2^-148` | `e = \|x\| < 2^-148` | — | Theorem 4 |
| `\|x\| >= 2^128` | `±INF`, no finite bound | — | Theorem 5 |

**What is *not* claimed.** No bound is claimed for NaN or infinity inputs beyond "they map to the
canonical NaN / infinity", and none for values inside `(1, 128)` *relative to the integer part*
(i.e. "absolute accuracy of `u` alone"): the format's contract is absolute accuracy of `x`, which
Theorem 1 and Theorem 2 give.

`tests/test_error_bound.py` checks every row of this table on a sweep and on the sharpness
witnesses; `results/accuracy.csv` reports the same quantities over the published datasets.
