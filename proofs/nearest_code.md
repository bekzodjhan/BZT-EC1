# The nearest-code lemma for the A21H ring grid (F-A20)

Status: **structural lemmas proved, the global statement verified exhaustively.** A fully
analytic proof of the global statement is an open item (see §6). This is the note the master plan
asks for under F-A20: "lemma + reduced-domain exhaustive proof + regression".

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

## 5. Theorem — candidate sufficiency (verified exhaustively)

For every `u ∈ [0, 1)`, the nearest ring code lies in `{r0 - 1, r0, r0 + 1}`.

**What is proved.** Lemma 1 says a candidate outside the six can only be nearer if the seed's
level is wrong by two or more, or if the true nearest point sits inside the seed's half-step
interval while belonging to another level — and in that case it must be an *adjacent code* by
Lemma 1. **What is not proved analytically** is that the clamp in §4 never leaves the seed two
levels away from the true nearest level (a case analysis over the exponent of `d`, doable but not
done here).

**What is verified.** The statement is checked over the entire domain, not sampled:

| check | command | result |
|---|---|---|
| every Voronoi cell interior, all codes | `python3 -m core.cli benchmark --suite ring-window` | 8,388,608 codes per grid, worst `abs(r* - r0) = 1`, **0 violations** |
| the same for the plural format and the uniform grid | same suite | `a21h1u/fix`: worst offset 0, 0 violations |
| brute force against the reference encoder | `python3 -m core.cli benchmark --suite nearest` | 4 formats, **0 counterexamples** |
| C fast path vs the exact reference | `make -C csrc check` | 1,600,000 random values, **0 mismatches** |
| ties at every seam | `python3 -m benchmarks.tie_hunt --per-grid 400` | 2,005 values, 0 disagreements, 0 non-canonical |
| regression in CI | `tests/test_nearest_code.py`, `tests/test_ring_window.py`, `tests/test_tie_hunt.py` | pass |

The domain reduction is exact: `n` enters the value map only as an additive integer and the
geometry of `u(r)` does not depend on it, so one cell (here `n = 1`) covers all `n ∈ [1, 128)`.
The scan walks each cell's interior, which is where a counterexample would have to be: a code's
own value is its own nearest code by definition.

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

1. Analytic proof that the seed's level is at most one away from the nearest level (the only
   remaining gap in §5). Until then the theorem is *verified*, not *proved* — and the master plan
   status for it is `author-tested + exhaustively verified`, not `formally proven`.
2. The same statement for the legacy variants (`a22`, `a23`, `a21`, `a21_fix`) is verified by the
   same suites but not written out separately.
