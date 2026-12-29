# Algorithms

## 1. A21H encode

```
encode(x):
    if x is nan  -> canonical NaN
    if x is +-inf -> +-INF code
    s, a = sign, |x|
    if a == 0 -> s | 0x20000000                     # canonical +-0
    if BODY cannot hold a -> s | 0x3FE00000         # overflow to +-inf
    cands = []
    body = body_code(a)                             # rounded, with its exact value
    if body is not None and value(body) != 0: cands.append(body)
    if 1 <= a < 128:                                # the zone
        for dr in -2..2:                            # hull grid, exact neighbours
            for dn in 0..1:
                cands.append(hull_code(n + dn, r_of_u(u) + dr))
        for dr in -2..2:                            # uniform grid, exact neighbours
            cands.append(uniform_code(n, r_of_u_fix(u) + dr))
    if cands is empty -> s | 0x20000000             # underflow to zero
    return s | min(cands, key=(|value - a|, class_rank, payload & 1, code))
```

`r_of_u` is an approximate inverse (continued-fraction style seed); the exact value of each
candidate is then recomputed with `u_of_r`, so the choice is made on exact rationals, never on
the seed's accuracy. Five neighbours per grid are evaluated; the seed is exact to within one
grid step for the hull grid (measured, see `docs/PROOFS.md`).

Complexity: `O(1)` — a fixed number of rational operations (12 candidates), independent of the
value. Measured 156 us per value in pure Python, 44 ns in the C implementation.

## 2. A21H decode

```
decode(code):
    s, cls, payload = sign, class, low 29 bits
    if cls == 11 -> nan
    if cls == 01 -> BODY decode (subnormal / normal / reserved INF)
    n, r = payload >> 22, payload & (2^22 - 1)
    u = u_of_r(r)                                   # hull or uniform, exact Fraction
    return s * (n + u)
```

Total: every one of the 2^32 codes decodes, `O(1)`, no table.

## 3. `dyadic(code)` — the bridge to exact arithmetic

```
dyadic(code) -> (sign, p, k)  with value = sign * p / 2^k, or None for NaN / +-INF
```

For BODY: `p = (2^21 | m)`, `k = 127 + 21 - E` (and `p << -k` when the value is an integer).
For a ring code: `k = u.denominator.bit_length() - 1`, `p = n * 2^k + u.numerator`.

This is the function the old BZT-CE32 v1.3 code lacked: it read binary32 fields instead, which
is why hull values (down to `2^-49`) were silently misread. See `docs/KNOWN_ISSUES.md` F-A16.

## 4. ExactSum

```
bins: dict[k -> integer], other: Fraction

add_dyadic(sign, p, k):   bins[k] += sign * p
add_fraction(v):          k = log2(v.denominator) if it is a power of two -> bins[k]
                          else other += v
add_product_codes(a, b):  (sa,pa,ka) * (sb,pb,kb) = (sa*sb, pa*pb, ka+kb)  -> bins

value:
    kmax = max(bins)
    return other + sum(p << (kmax - k)) / 2^kmax
```

No rounding happens until `value` is read. `add_codes` / `mul_codes` read it once and call
`fmt.encode`, which rounds nearest-even — that is the definition of a correctly rounded
operation. Cost: `O(1)` per term, `O(number of distinct exponents)` memory (at most 50 here).

## 5. Accuracy metrics

```
error(x)   = |decode(encode(x)) - x|            Fraction, exact
relative   = error(x) / |x|                      skipped when x == 0
summarize  = max, mean, median, p90, p99, p99.9  floats only at the reporting boundary
```

Percentiles use linear interpolation between order statistics.

## 6. Benchmark timing

```
for 5 independent runs:
    t0 = perf_counter(); f(); samples.append(perf_counter() - t0)
report median, IQR (inclusive quartiles), min, max
```

No warm-up is discarded (the first run is kept), no outlier is removed: with 5 samples the
honest report is median plus IQR, and the IQR is printed next to every number.
