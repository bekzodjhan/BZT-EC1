# What 32 bits cannot do

The question this project keeps meeting: can one 32-bit format beat binary32 *and* posit32 on
every axis at once? This note answers it with counting, not with measurements. Three results:

1. binary32 is within **0.6% of the information-theoretic optimum** for its own relative spec;
2. that leaves **no room** for a zone: matching binary32's relative accuracy and improving the
   absolute accuracy by even one bit does not fit in 32 bits;
3. therefore every format that gains a zone **must** give up relative accuracy — the family, not
   a single format, is the only way to be best on every workload.

Everything below counts *codes*, not bits of a field layout. A 32-bit format has at most 2^32
codes; a claim about error bounds is a claim about how many distinct values must fit in that
space.

## 1. The relative-accuracy ceiling

**Theorem 1.** Let `F` be any format with at most `2^32` codes. If `F` has relative error
`rho(x) <= 2^-r` for every `x` in `[2^-126, 2^128)`, then `r <= 24`.

*Proof.* Let `B_k = [2^k, 2^(k+1))`, `k = -126..127`: 254 binades. Take two consecutive codes
`a < b` inside `B_k`. The midpoint `m = (a+b)/2` is not representable, so its error is at least
`(b-a)/2`; since `m >= 2^k` the hypothesis forces `b - a <= 2^(k-r+1)`. The binade is `2^k` wide,
so it must contain at least `2^k / 2^(k-r+1) = 2^(r-1)` codes. With both signs:

```
2 * 254 * 2^(r-1) = 254 * 2^r  <=  2^32
=>  2^r <= 2^32 / 254 = 16,908,533  =>  r <= 24.01
```

so `r <= 24`. ∎

**What this means.** `r = 24` is attainable — binary32 is exactly that, and it needs
`254 * 2^24 = 4,261,412,864` codes, **99.2% of the 2^32 space**. The remaining 0.8% is what pays
for the sign, the exponent field and the specials. Binary32 is not a historical accident; it is
within a rounding error of optimal for the specification "24 bits of relative accuracy over the
whole range".

No 32-bit format can have relative error `2^-25` across binary32's range. Any paper or design
that claims it is either not covering that range, or is counting differently.

## 2. The zone has to be paid for

**Theorem 2.** Let `F` have absolute error `<= 2^-k` on `[1, 2^m)` and relative error `<= 2^-r`
on the remaining binades of `[2^-126, 2^128)`. Then

```
(2^m - 1) * 2^k  +  (254 - m) * 2^(r-1)  <=  2^31        (one sign half)
```

*Proof.* On `[1, 2^m)` the spacing must be `<= 2^(1-k)`, so the zone needs `(2^m - 1) * 2^k`
codes. Each remaining binade needs `2^(r-1)` codes by the argument of Theorem 1. ∎

Evaluating it for the shapes this repository actually uses:

| zone | `k` (absolute) | zone codes | largest feasible `r` | fits? |
|---|---|---|---|---|
| `[1,2)` | 24 | 16,777,216 | 24 | ✓ (0.3% slack — this is binary32 itself) |
| `[1,2)` | 25 | 33,554,432 | **23** | loses a bit of relative accuracy |
| `[1,4)` | 27 | 402,653,184 | 23 | ✓ |
| `[1,4)` | 28 | 805,306,368 | 23 | ✓ (Z29) |
| `[1,8)` | 27 | 939,524,096 | 23 | ✓ |
| `[1,128)` | 23 | 1,065,353,216 | 23 | ✓ (A21H's budget) |
| `[1,128)` | 24 | 2,130,706,432 | **17** | ✓ but `r` collapses |

Two rows carry the argument. `[1,2)` at `k = 24` is binary32: it fits with 0.3% to spare, and the
0.3% is all the room that exists. Move to `k = 25` — one bit better in the zone — and the best
possible relative accuracy drops from `2^-24` to `2^-23`. The `[1,4)` / `k = 28` row is Z29: an
0.81e9-code zone plus 247 binades of 22-bit relative accuracy uses 1.44e9 of the 2.147e9 available
per sign, which is why Z29 has slack to spare and A21H does not.

## 3. Why no single format can win everywhere

**Theorem 3.** No 32-bit format has relative error `<= 2^-24` on `[2^-126, 2^128)` *and*
absolute error `<= 2^-25` on `[1,2)`.

*Proof.* Apply Theorem 2 with `m = 1`, `k = 25`. The zone needs `2^25 = 33,554,432` codes; the
remaining 253 binades at relative `2^-24` need `253 * 2^23 = 2,122,317,824`; the total is
`2,155,872,256 > 2^31 = 2,147,483,648`. Infeasible by 8.4 million codes. ∎

**Corollary 3.1.** You cannot improve binary32's zone accuracy by even one bit without giving up
a bit of relative accuracy. Binary32's absolute error at `[1,2)` is already `2^-24`; `2^-25`
costs a bit, and the table above shows exactly one bit.

**Corollary (the honest answer to "beat everything").** The set of achievable formats is a
Pareto surface over (zone width, zone absolute accuracy, relative accuracy, ordering, specials,
speed). Every point on it is optimal for some workload and worse than its neighbours for others.
"Best in every area" is not a design that is hard to find; it is a point that does not exist.

The professional response is the one this repository now implements:

* **a family** — each member is the best measured choice for one workload shape;
* **a selector** — `core.cli select --dataset ... --max-abs ... --max-rel ...` picks the member
  from the measured CSVs, so the *system* is never worse than the best member for that dataset;
* **a ledger** — every claim carries the measurement or the proof that supports it.

## 4. Why z128 has no near-integer ring, and A21H's order pays for its ring

A21H's best measured number is near integers: 1.48e-08 against z128's 1.19e-07. The obvious
question is why z128 does not simply add the same refinement. The answer is a second counting
argument.

**Theorem 4.** In a format whose code order is the value order, every value interval `[n, n+1)`
owns a contiguous block of codes. Refining the resolution near `n` by a factor `f` therefore
multiplies *that interval's block* by up to `f`, and the zone can only cover as many intervals as
the payload allows — the cost is paid in zone width, not only near the integers.

*Proof.* Monotone order means the codes for `[n, n+1)` cannot be interleaved with codes for any
other interval. If the block must carry a uniform grid at spacing `2^-22` (that is `2^22` points)
plus a band of width `eps` at spacing `2^-22 / f` (that is `eps * f * 2^22` extra points), the block
grows by `eps * f`. A refinement factor `f = 16` over a band `eps = 2^-4` grows every block by
`2^-4 * 16 = 1`, i.e. **doubles the payload per interval**, so a zone of 128 intervals becomes a
zone of 64 at the same accuracy. ∎

The numbers for the two designs:

| | A21H | z128 |
|---|---|---|
| payload codes | `2^30` (two 29-bit classes: hull + ring) | `2^29` (three modes, one payload) |
| zone `[1,128)` | ring: `128 * 2^22 = 2^29` codes | `127 * 2^22 = 532,676,608` codes |
| near-integer refinement | separate hull class over the *same* range | none — the block is one grid |
| spare payload | 0 in the ring; `2^29` in the hull | 4,194,304 = `2^15` per interval (0.8%) |
| code order | **not** the value order (AUD-008) | the value order |

A21H can afford both grids because it puts them in different classes — and that is exactly the
choice that breaks its code order: the classes cover the same values, so their codes cannot be
sorted by value. A monotone format has to choose, and z128 chooses the uniform zone.

Doubling the resolution over `[1,128)` inside one interval's block would need `128 * 2^22 =
536,870,912` extra codes — the entire payload, on top of the zone. That is Theorem 2 again, one
level down.

## 5. Where each member sits

Measured on the same data, exact rational reference (`results/design_space.csv`, and the
per-dataset tables in `results/REPORT.md`):

| format | zone | zone absolute (measured) | relative outside (measured) | code order | specials |
|---|---|---|---|---|---|
| binary32 `p24` | `[1,128)` | 3.81e-06 | 5.5e-08 | monotone | exact |
| A21H `a21h14` | `[1,128)` | 1.19e-07 | 1.2e-07 | monotone | exact |
| posit32 (es=2) | `[1,4)` | 7.45e-09 | 1.9e-09 | monotone | no ±inf |
| Q16.16 | `[0,32768)` | 7.63e-06 | — (fixed) | monotone | none |
| `z4` | `[1,4)` | **3.70e-09** | 2.0e-07 | monotone | exact |
| `z64` | `[1,64)` | 5.94e-08 | 1.2e-07 | monotone | exact |
| `z128` | `[1,128)` | 1.19e-07 | 1.2e-07 | monotone | exact |

`z4` wins the zone column by 2x over posit32 and 32x over binary32 and A21H, and pays 4x in the
relative column against binary32. `z128` matches A21H's zone accuracy with a code space that is
monotone in value and an encoder that is 15x faster. That is the trade Theorem 3 says cannot be
avoided, and the selector exists so that no workload has to accept the wrong side of it.
