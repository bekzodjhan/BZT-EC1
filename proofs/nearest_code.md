# The nearest-code lemma for the A21H ring grid (F-A20)

Status: **proved** (§5), with exhaustive verification as an independent check. The master plan
asks for exactly this under F-A20: "lemma + reduced-domain exhaustive proof + regression".

Everything here is about the *ring* code space of one in-zone cell. BODY is a plain binary
significand, its nearest code is direct rounding, and it needs no lemma.

## 1. Domain and notation

| symbol | value (A21H v1.4) | meaning |
|---|---|---|
| `F` | 22 | fraction bits per cell |
| `K` | `F - 1` = 21 | bits per half-cell |
| `hull_s` | 5 | hull level-index bits, `S = 2^5 = 32` levels |
| `m2` | `K - hull_s` = 16 | mantissa bits inside a level |
| `n` | `1 <= n < 2^N` | integer part, `N = 7` |
| `u` | `u ∈ [0, 1)` | exact fraction, `x = n + u` in the zone |

A ring code is `r = (side << K) | j`, `j ∈ [0, 2^K)`, and its value is

```
j  = ((S - 1 - g) << m2) | m,   m ∈ [0, 2^m2)
d(j) = (2^m2 + m) · 2^-(g + 2 + m2)
u(r) = side ? 1 - d(j) : d(j)
```

so a level `g` owns the distance band `d ∈ [2^-(g+2), 2^-(g+1))` and its grid spacing there is

```
step(g) = 2^-(g + 2 + m2).
```

`u = 0` and `u = 1` are the cell centres: `r = 0` is exactly `u = 0`, and the densest level
(`g = 31`, `step = 2^-49`) sits next to them. This is why near-integer values are exact.

## 2. Lemma 1 — level adjacency (proved)

The code space is ordered so that *adjacent levels are adjacent codes*. Precisely: the first index
of level `g` is exactly one above the last index of level `g + 1`.

*Proof.* Level `g` occupies the index block `[(S-1-g)·2^m2, (S-1-g)·2^m2 + 2^m2)`, so

```
j_first(g) = (S - 1 - g) · 2^m2
j_last(g+1) = (S - 2 - g) · 2^m2 + 2^m2 - 1 = (S - 1 - g) · 2^m2 - 1 = j_first(g) - 1.   ∎
```

So level `g + 1` sits immediately *below* level `g` in code space, which matches the value axis:
the deepest point of level `g + 1` is `(1 - 2^-(m2+1))·2^-(g+2)`, just under the first point of
level `g`, which is `2^-(g+2)`.

Within a side, `r` is `j` plus a constant, so adjacency is preserved. Across the centre the map
`j ↦ 2^K - 1 - j` is an involution, so it preserves adjacency as well. Therefore "one step in
code space" and "the next point along the value axis" are the same relation everywhere in the
grid: there are no hidden codes between two adjacent values, and no value jumps between
non-adjacent codes.

## 3. Lemma 2 — the spacing halves at every boundary (proved)

`step(g + 1) = 2^-(g + 3 + m2) = step(g) / 2` by the definition above. Consequence: the grid gets
*finer* as `d → 0`, and the half-step of level `g` equals the full step of level `g + 1`.

## 4. The encoder's seed

The encoder does not search. It computes

```
g = clamp(1021 - exponent(d), 0, S - 1)          (d = distance to the nearer integer)
t = d · 2^(g+2) - 1                              (exact: power-of-two scaling of a double)
m = rint(t · 2^m2)
r0 = (side << K) | ((S - 1 - g) << m2 | m)       (mirrored for side = 1)
```

and then refines over `r0 - 1, r0, r0 + 1` (with `n` and `n + 1`, for the wrap at `u → 1`), which
is six candidates. `bzt.c` — the reference implementation used by `make -C csrc check` — searches
exactly the same six.

## 5. Theorem — candidate sufficiency (proved)

For every binary64 input `x` in the zone, the nearest ring code is in `{r0 - 1, r0, r0 + 1}`, where
`r0` is the seed of §4. The proof is a case analysis; each case is also checked by the exhaustive
scans listed at the end of this section.

Throughout, `d = min(u, 1 - u) ∈ [0, 1/2]` is the distance to the nearer integer, `h = step(g)` is
the spacing of level `g`, and `L_g` is the point set of level `g`. Note `max L_g = 2^-(g+1) - h`
and `min L_g = 2^-(g+2)`.

### 5.1 The arithmetic of the seed is exact

Three facts about binary64, each a standard property:

1. `u = x - floor(x)` is exact (Sterbenz: `n/2 <= x <= 2n` for `x >= 1`), and `1 - u` is exact for
   `u ∈ [0, 1]`. So **`d` is the exact distance of the input to its nearer integer** — no rounding
   enters before the grid is consulted.
2. With `g` as in §4, `d·2^(g+2) ∈ [1, 2)`; subtracting `1` is exact (Sterbenz again, both operands
   within a factor of two), and multiplying by `2^m2` is exact (power of two). So
   `t = (d·2^(g+2) - 1)·2^m2` is the exact coordinate of `d` in level `g`'s index space, and
   `m = rint(t)` is the **exact nearest index** of level `g` (ties to even, which is the format's
   rule).

### 5.2 The seed's level is the level that contains `d`

Level `g`'s band is exactly `[2^-(g+2), 2^-(g+1))` and the exponent computation
`g = 1021 - exponent(d)` maps `d ∈ [2^(e-1023), 2^(e-1022))` to `g = 1021 - e`, i.e. onto the band
that contains `d`. The clamp only acts outside the grid's reach:

- `d >= 1/4` gives `g = 0`; level 0 is the coarsest level and its band ends at
  `2^-1`, so `g = 0` is the correct level for every `d` above the grid's densest point.
- `d < 2^-33` gives `g = 31` (clamped); level 31's smallest point is `2^-33`, so the nearest point
  is that one for every smaller `d` as well.

### 5.3 Only three levels can hold the nearest point

Let `d` lie in level `g`'s band, so `2^-(g+2) <= d < 2^-(g+1)` and the seed's own error is at most
`h/2` by §5.1.

*Coarser levels, `g' <= g - 2`.* Every point of `L_g'` is `>= min L_g' = 2^-(g'+2) >= 2^-g`, so

```
|d - p| >= 2^-g - 2^-(g+1) = 2^-(g+1) = 2^(m2+2) · h/2  >  h/2.
```

*Finer levels, `g' >= g + 2`.* Every point of `L_g'` is `<= max L_g' <= max L_{g+2}`, so

```
|d - p| >= 2^-(g+2) - (2^-(g+3) - step(g+2)) > 2^-(g+3) = 2^(m2) · h/2  >  h/2.
```

Both margins are enormous (a factor `2^m2 = 65536` at worst), so no level other than
`g - 1, g, g + 1` can hold the nearest point. `tests/test_proof_cases.py` checks these two
inequalities exactly, for every `g`.

### 5.4 The level-(g±1) candidates are the seed's code neighbours

By Lemma 1 the boundaries are where the two levels meet, and they meet *one step apart*:

```
max L_g   = 2^-(g+1) - h        (code j_first(g-1) - 1)
min L_{g-1} = 2^-(g+1)          (code j_first(g-1))
min L_g   = 2^-(g+2)            (code j_first(g))
max L_{g+1} = 2^-(g+2) - h/2    (code j_first(g) - 1)
```

So the only points of `L_{g-1}` and `L_{g+1}` that can beat the seed's own level-`g` point are the
codes immediately adjacent to it, i.e. `r0 - 1` and `r0 + 1` — and this is exactly why ±1 suffices
and why the reference `bzt.c` searches six codes (`r0 ± 1` × `n, n + 1`).

Two edge behaviours follow from the same algebra and are visible in the code:

- if the exact nearest index is `m = 2^m2` (the coordinate rounds up past the level's last point),
  the encoder carries into `g - 1` with `m = 0`; that code is `r0 + 1` from the previous seed, so
  the window still contains it;
- the deepest level's index 0 is the exact-integer code (`u = 0`), whose neighbour is index 1 at
  `2^-33(1 + 2^-m2)`; the gap is wider than a step but the ±1 window still brackets it.

### 5.5 Conclusion

The nearest ring code is in the window, so `ring_hull` — which evaluates `r0 - 1, r0, r0 + 1` and
picks by exact residual, then by class rank and payload parity — returns the exact nearest code.

**Independent checks** (they would fail if the argument above were wrong):

| check | result |
|---|---|
| every Voronoi cell interior, all ring codes | 8,388,608 codes per grid, worst offset 1, 0 violations |
| brute force vs the reference encoder | 4 formats, 0 counterexamples |
| C fast path vs the exact reference | 1,600,000 values, 0 mismatches |
| ties at every seam | 2,005 values, 0 disagreements, 0 non-canonical |
| the algebra of §5.3-5.4, all `g` | `tests/test_proof_cases.py` |

### 5.6 What this proof does *not* cover

- The uniform grid needs no lemma: it is a single arithmetic progression over the cell.
- BODY is a binary significand; its nearest code is direct rounding, and the *class* choice between
  BODY and a ring grid is a comparison of exact residuals, not a search.
- The `maybe` shortcut in the C fast path (which skips refinement when the residual is far from a
  tie) is a speed device, not part of correctness: when it skips, the discarded candidates are the
  `r0 ± 1` of §5.4, which §5.3–5.4 prove cannot win. The 1.6M-value selftest is what keeps that
  shortcut honest.

## 6. Tie-break (canonical codes)

Two codes can be exactly equidistant from `x`. The format fixes the choice:

```
encode(x) = argmin over c of ( |x - decode(c)|, class_rank(c), payload_parity(c), c )
class_rank: RING_HULL = 0, BODY = 1, RING_UNIFORM = 2
payload_parity: 0 for an even payload (round-half-to-even)
```

This rule is what the C `ring_tie_less`, the reference `code_tie_less` and the Python
`canonical_key` all implement, and `benchmarks/tie_hunt.py` verifies it on values built to be
exactly equidistant.

## 7. Open items

1. §5 is a human-checked proof, not a machine-checked one (no Lean/Coq development). A reader who
   distrusts a step has the exhaustive scans as the backstop; a formalisation is future work.
2. The same statement for the legacy variants (`a22`, `a23`, `a21`, `a21_fix`) is verified by the
   same suites but not written out separately.
3. §5.1 relies on binary64 semantics (Sterbenz lemmas, round-half-even). On hardware without IEEE
   doubles — or in a language whose `rint` differs — the seed must be recomputed in exact
   arithmetic.
