# Format specification

> **Normative constants live in `spec/a21h14.json`.** This document is the prose companion: the
> derivation, the reasoning and the worked examples. Bit positions, masks, the bias, the zone and
> the special-value codes are generated from the JSON into `generated/a21h14_layout.{py,h}` and
> checked against this file by `python3 tools/layout_inventory.py`. If the two ever disagree, the
> JSON wins and the prose is the bug.

Five formats, all 32 bits. `A21H v1.4` is the one this project exists for; the other four are
baselines that make its trade-offs measurable.

Notation: bit 31 is the most significant. `E` is the exponent field width, `M` the significand
width, `N` the zone width (the ring grid covers `[1, 2^N)`), `F` the fraction field of a ring
payload.

---

## 1. BZT-A21H v1.4 (`a21h14`) — ACCEPT

| bits | field | meaning |
|---|---|---|
| 31 | `s` | sign (0 = +, 1 = -) |
| 30..29 | `class` | `00` hull ring, `01` BODY, `10` uniform ring, `11` NaN |
| 28..21 | `E` | BODY: biased exponent, bias 127; `E = 0xFF` is reserved |
| 20..0 | `payload` | BODY: 21-bit significand `m`; ring: the low 21 bits of `n << 22 | r` |

Ring payload split (normative, class `00` and `10`): the class field is followed by `n` and `r`
packed as one 29-bit integer `payload29 = n * 2^22 + r`, i.e. `n` = bits 28..22 (7 bits, the
integer part, `1 <= n <= 127` canonical) and `r` = bits 21..0 (22 bits, the fraction index).

**BODY** (`class = 01`), `E` in `1..254`:

```
value = (-1)^s * 2^(E-127) * (1 + m / 2^21)
```

**BODY subnormal** (`E = 0`): `value = (-1)^s * m * 2^-147`.
**BODY reserved** (`E = 0xFF`): every payload decodes to `+inf` (or `-inf`); this is
4,194,304 codes, all of them meaningful, none of them a hole.

**Ring** (`class = 00` hull grid, `class = 10` uniform grid), for `x = n + u`:

```
uniform (class 10):  u = r / 2^22
hull    (class 00):  u = hull_map(r)         with K = 21, H = 5, m2 = K - H = 16
    r = 0                ->  u = 0
    side = r >> K        (0 = lower half of the cell, 1 = upper half)
    j    = r & (2^K - 1)
    side = 1             ->  j = (2^K - 1) - j       (mirror, so code order = value order)
    g    = (2^H - 1) - (j >> m2)                     (level, 0..31)
    m    = j & (2^m2 - 1)
    d    = 2^-(g+2) * (1 + m / 2^m2)
    u    = 1 - d if side == 1 else d
```

Level `g` covers `d` in `[2^-(g+1), 2^-g)` with step `2^-(g+m2+2)`; the finest step is
`2^-49 = 2^-(31+16+2)` at `g = 31`, which is the `2^-49` quoted above. The ring stores `n`
exactly, so the quantization step is **absolute**: `2^-23` on the uniform grid, down to `2^-49`
near an integer on the hull grid. Upside-down code order (`g` decreasing with `j`) is what makes
the payload monotone in the value.

**Reserved ring payloads (`a21h14`)** — codes with `n = 0` are non-canonical and decode to
`+-u(r)`, a value in `(0, 1)`. They carry 2 * 2^22 codes of extra values and are never emitted by
the encoder. `a21h1h` / `a21h1u` treat the same structural case differently (§1.1): there `n = 0`
decodes to `+-0`. The difference is a documented defect (F-S2), not an accident; unifying it
changes the value set and therefore waits for a format version bump.

**Specials**

| value | code |
|---|---|
| `+0` | `0x20000000` |
| `-0` | `0xA0000000` |
| `+inf` | `0x3FE00000` |
| `-inf` | `0xBFE00000` |
| NaN | any code with `class = 11` (canonical `0x7FFFFFFF`) |

Infinity is **not** a constant of the family, it is a function of the layout:

```
inf_code(layout) = (BODY << (31 - class_bits)) | ((2^E_bits - 1) << M_bits)
```

For §1 (`E = 8`, `M = 21`, 2 class bits) that is `0x3FE00000`; for §2 (`E = 10`, `M = 19`) it is
`0x3FF80000`; for §1.1 (`E = 8`, `M = 22`, 1 class bit) it is `0x3FC00000`. Both the Python engine
and the C core shipped the `E = 8` constant hardcoded, which made `a21h14_n9` encode infinity — and
every overflow — as `0x3FE00000`, i.e. `2^512` (defect F-S5, `AUDIT_P1.md`). A layout-dependent
constant is normative from v0.9.0.

**Tie-break** inside a grid: nearest value, then lowest class rank, then even payload LSB. The
order matters: a BODY code that ties with a ring code wins because class rank `01` < `00`/`10`, and
only two codes of the *same* class compare their LSB. `a21h1h`/`a21h1u` implemented only "nearest,
first candidate wins", so an exact tie could return an odd payload (defect F-S6, `AUDIT_P1.md`);
all encoders now use the full key `(distance, class rank, payload LSB, code)`.

**Ordering**: `sort_key(code) = (bucket, +-|v| * 2^148)` is exact over all 2^32 codes without
float. `bucket` is `0` for `-inf`, `1` for negative finite, `2` for `+0`/`-0`, `3` for positive
finite, `4` for `+inf`, `5` for NaN.

**Worked example** — `1.0000001`:

```
encode -> 0x0049AD7F   (class 00, hull ring, g = 20)
decode -> 1099511737727 / 1099511627776 = 1.000000099999852
error  -> 1.48e-10  (binary32: 1.19e-8, i.e. 80x worse)
```

## 1.1 BZT-A21H1 — one class bit (`a21h1h`, `a21h1u`) — EXPERIMENTAL

Same geometry as §1 with the class field cut to one bit, which buys one significand bit. Two
variants share the layout; only the grid behind the ring class differs.

| bits | field | meaning |
|---|---|---|
| 31 | `s` | sign |
| 30 | `class` | `0` = BODY, `1` = RING |
| BODY | | |
| 29..22 | `E` | biased exponent, bias 127; `E = 255` is reserved |
| 21..0 | `m` | 22-bit significand |
| RING | | |
| 29..23 | `n` | integer part, 7 bits, `1 <= n <= 127` canonical |
| 22..0 | `r` | fraction index, 23 bits |

```
BODY,     1 <= E <= 254:  value = (-1)^s * 2^(E-127) * (1 + m / 2^22)
BODY,     E = 0:          value = (-1)^s * m * 2^-148              (subnormal)
BODY,     E = 255:        m = 0   -> (-1)^s * inf
                          m != 0  -> NaN                          (all 2^22-1 payloads)
RING,     n = 0:          value = (-1)^s * 0                        (reserved, never emitted)
RING,     n >= 1:         value = (-1)^s * (n + u)
```

Ring `r` is 23 bits, so `K = 22`, `H = 5`, `m2 = 17`, and the hull map of §1 applies verbatim with
those constants; the uniform variant is `u = r / 2^23`. The finest hull step is
`2^-(31+17+2) = 2^-50`.

Specials: `+0 = 0x00000000`, `-0 = 0x80000000`, `+inf = 0x3FC00000`, `-inf = 0xBFC00000`,
canonical NaN `= 0x3FFFFFFF` (any `E = 255` code with `m != 0` is NaN). The tie-break is the full
key of §1, not "first candidate wins". Tie-break and ordering as
in §1. The format is `status: experimental` — it exists to price the second class bit, and the
answer is in `RESULTS_SUMMARY.md` §10.

## 2. BZT-A21H N=9 (`a21h14_n9`) — EXPERIMENTAL

Same rules, `E = 10` bits, `M = 19`, `N = 9` (zone `[1,512)`), `F = 20`, bias 511,
`E_max = 1023`. Wider zone, 19-bit significand.

Bounds, with the constants of §1 substituted: BODY `E` = bits 29..20, `m` = 19..0; ring
`n` = bits 28..20 (9 bits, `1..511` canonical), `r` = 19..0 (20 bits, `K = 19`, `m2 = 14`);
subnormals are `m * 2^-529`; the finest hull step is `2^-47`. The payload is 29 bits wide, so
`N + F = 29` holds for every zone width, exactly as in §1.

Registered, tested, and measured in the zone-width ablation (`RESULTS_SUMMARY.md` §9).

## 3. IEEE binary32 (`p24`) — baseline / oracle

| bits | field |
|---|---|
| 31 | sign |
| 30..23 | biased exponent, bias 127 |
| 22..0 | fraction |

`value = (-1)^s * 2^(E-127) * (1 + f/2^23)`; subnormals `f * 2^-149`; `E = 0xFF` gives
`+-inf` (`f = 0`) or NaN. Encoding is done from a `Fraction` with round-half-to-even, so a
value is rounded once, not twice.

## 4. Q16.16 (`q1616`) — baseline

Two's complement, 16 integer bits and 16 fractional bits: `value = code_signed / 2^16`,
range `[-32768, 32767.9999847412109375]`. No signed zero, no infinity, no NaN. A value outside
the range raises `EncodeError` instead of wrapping.

## 5. posit32 es = 2 (`posit32`) — baseline

Sign, variable-length regime, 2-bit exponent, fraction; `0x80000000` is NaR (the only NaN);
there is no infinity and no `-0`; `maxpos = 0x7FFFFFFF` is finite (`1.329e36`). The
implementation is validated against the published posit8/posit16 tables.

---

## Cross-format summary

| | `a21h14` | `p24` | `q1616` | `posit32` |
|---|---|---|---|---|
| significand | 21 | 24 | 16 (fixed) | <= 30 (tapered) |
| range | `5.6e-45 .. 3.4e38` | `1.4e-45 .. 3.4e38` | `+-32768` | `7.5e-37 .. 1.33e36` |
| `+0` / `-0` | yes / yes | yes / yes | 0 only | yes / no |
| `+-inf` | yes | yes | no | no |
| NaN | yes | yes | no | NaR only |
| absolute-error zone | `[1,128)` | no | no | no |
| dyadic (exact accumulate) | yes | yes | yes | no |

## Choosing the zone width `N`

The payload is 29 bits, so `N + F = 29`: every extra zone bit is one ring fraction bit. Measured on
13 datasets (`results/zone_width.csv`, `docs/RESULTS_SUMMARY.md` §10):

| N | F | median in-zone abs | `2^-20` violations | in-zone share |
|---|---|---|---|---|
| 5 | 24 | 1.32e-08 | 1186 | 0.38 |
| 6 | 23 | 2.91e-08 | 780 | 0.47 |
| **7** | 22 | 5.90e-08 | **4** | 0.64 |
| 8 | 21 | 1.18e-07 | 4 | 0.64 |
| 9 | 20 | 1.60e-07 | 4 | 0.64 |

A wider zone does not buy absolute precision; it costs it, because `F` shrinks. The rule is:

> **Pick the smallest `N` whose zone covers the workload's magnitudes.**

`N = 7` covers a ledger bounded by 128 and is the most precise width that does. `N = 8` and `N = 9`
keep the same promise with worse precision (dominated). `N = 5`/`N = 6` are more precise inside
their zone but break the promise above 32/64. `a21h14_n9` (E = 10) is a different trade — range,
not zone.

The zone width is a **format parameter, not a tuning knob**: changing it changes every code's
meaning, so it requires a version bump.

## 6. Reference vectors (normative)

Every row below is decoded by two implementations that share no code: `core.get(...).decode`
(engine) and `modules/numeric/independent.py` (transcribed from this document). A change to either
must keep both columns and the table in agreement.

| format | code | meaning | decoded value (exact) |
|---|---|---|---|
| `a21h14` | `0x00000000` | +0 | `0` |
| `a21h14` | `0xA0000000` | -0 | `0` |
| `a21h14` | `0x3FE00000` | +inf | `inf` |
| `a21h14` | `0x7FFFFFFF` | NaN | `nan` |
| `a21h14` | `0x0049AD7F` | 1.0000001 (worked example) | `1099511737727/1099511627776` |
| `a21h14` | `0x5F800000` | ring n=126, r=0 | `126` |
| `a21h14` | `0x1FFFFFFF` | ring n=127, r=max (just below 128) | `1099511627775/8589934592` |
| `a21h14` | `0x20000001` | min subnormal (BODY E=0, m=1) | `1/178405961588244985132285746181186892047843328` |
| `a21h14` | `0x5F7FFFFF` | max finite (BODY E=254, m=max) | `528482303/4194304` |
| `a21h14_n9` | `0x00000000` | +0 | `0` |
| `a21h14_n9` | `0x3FFFFFFF` | +inf | `inf` |
| `a21h14_n9` | `0x7FFFFFFF` | NaN | `nan` |
| `a21h14_n9` | `0x20000001` | min subnormal (BODY E=0, m=1) | `1/1757388200993436087035366604564836663620975436836686184804982645551499054949799949343375268009332366074187855716219099657503228927927460816018951242525454630912` |
| `a21h14_n9` | `0x1FFFFFFF` | ring n=511, r=max | `4398046511103/8589934592` |
| `a21h14_n9` | `0x5F7FFFFF` | max finite | `528482303/1048576` |
| `a21h1h` | `0x00000000` | +0 | `0` |
| `a21h1h` | `0x1FC00000` | 1.0 (BODY E=127, m=0) | `1` |
| `a21h1h` | `0x3FC00000` | +inf (BODY E=255, m=0) | `inf` |
| `a21h1h` | `0x3FFFFFFF` | NaN (E=255, m=max) | `nan` |
| `a21h1h` | `0x40000001` | ring n=0 (reserved -> +0) | `0` |
| `a21h1h` | `0x40800000` | ring n=1, r=0 | `1` |
| `a21h1h` | `0x5F7FFFFF` | max finite (BODY E=254) | `541165879295/8589934592` |
| `a21h1u` | `0x00000000` | +0 | `0` |
| `a21h1u` | `0x1FC00000` | 1.0 | `1` |
| `a21h1u` | `0x3FC00000` | +inf | `inf` |
| `a21h1u` | `0x3FFFFFFF` | NaN | `nan` |
| `a21h1u` | `0x40000001` | ring n=0 (reserved -> +0) | `0` |
| `a21h1u` | `0x40800000` | ring n=1, r=0 | `1` |
| `a21h1u` | `0x5F7FFFFF` | max finite | `528482303/8388608` |
| `p24` | `0x00000000` | +0 | `0` |
| `p24` | `0x3F800000` | 1.0 | `1` |
| `p24` | `0x7F800000` | +inf | `inf` |
| `p24` | `0x7FC00000` | NaN | `nan` |
| `p24` | `0x00000001` | min subnormal | `1/713623846352979940529142984724747568191373312` |
| `p24` | `0x7F7FFFFF` | max finite | `340282346638528859811704183484516925440` |

## The Z family — zone-optimised members (experimental, v1.0)

A21H spends its payload on a seven-binade zone and pays with relative accuracy (`2^-22`). The Z
family parameterises that trade: a member `Z(m, k)` is fixed point on `[1, 2^m)` with grid
`2^-k`, float-like elsewhere. `proofs/limits.md` shows the trade cannot be avoided, so the family
is the way to be best on each workload.

```
bit 31   s         sign
bits 30..29 mode   00 = |x| in [0,1)       E (8 bits, 28..21, bias 127) | m (21 bits, 20..0)
                   01 = |x| in [1, 2^m)    p (29 bits, 28..0)
                   10 = |x| in [2^m, 2^128) E' (7 bits, 28..22) | m (22 bits, 21..0)
                   11 = NaN
mode 00  E in [1,126]:  x = (-1)^s * 2^(E-127) * (1 + m/2^21)
         E = 0:         x = (-1)^s * (m/2^21) * 2^-126          (subnormal, to 2^-147)
mode 01  x = (-1)^s * (1 + p * 2^-k),   p < (2^m - 1) * 2^k
mode 10  E' <= 127-m:   x = (-1)^s * 2^(E'+m) * (1 + m/2^22)
         E' >  127-m:   +-inf
```

Constraint: `(2^m - 1) * 2^k <= 2^29` — the zone has to fit in the 29-bit payload, which is what
fixes the frontier of Theorem 2.

| member | `m` | `k` | zone | absolute error | payload used |
|---|---|---|---|---|---|
| `z4` | 2 | 27 | `[1,4)` | `2^-28` = 3.7e-09 | 402,653,184 |
| `z16` | 4 | 25 | `[1,16)` | `2^-26` = 1.5e-08 | 503,316,480 |
| `z64` | 6 | 23 | `[1,64)` | `2^-24` = 6.0e-08 | 528,482,304 |
| `z128` | 7 | 22 | `[1,128)` | `2^-23` = 1.2e-07 | 532,676,608 |

* **Ordering.** The three modes partition the positive line, so the code order *is* the value
  order over the whole code space (NaN excepted) — the property A21H's spec claimed and did not
  have (AUD-008).
* **Specials.** `±0` in mode 00 (two codes), `±inf` in mode 10 above `E' = 127-m`, one canonical
  NaN at `3 << 29`. Every one of the `2^32` codes decodes without raising.
* **Encoder.** Nearest, ties to even, `O(1)`: one `floor(log2)` and one rounding, no search. That
  is why `z128` encodes 15x faster than A21H at the same zone accuracy.
* **Limits.** Relative `2^-22` on `[0,1)` and `2^-23` on `[2^m, 2^128)`; smallest positive value
  `2^-147`; no near-integer refinement beyond the zone grid. Theorem 3 explains why these cannot
  all be improved at once.

### Z arithmetic — fused multiply-add

`fma(a, b, c)` is defined as the exact value `a·b + c` rounded once by the rule above: **≤ 0.5 ulp**
of the result, and it is the only scalar op that can return a value that both `mul` and `add` would
miss. Special cases follow the arithmetic table (`inf·0` is NaN even though `c` is finite; an
infinite product plus an opposite infinity is NaN; a NaN operand wins), and the sign of a zero
result is `sign(a·b) & sign(c)`, the same rule `add` uses — so `fma(-0, 1, -0) = -0` while
`fma(-0, 1, +0) = +0`.

**It is not the accumulation path.** Measured over 2,000 steps onto a lead value, per-step `fma` and
per-step `mul`+`add` produce the *same* total to the last bit, because both round the accumulator on
every step and that is what a long sum loses (C81). What fixes accumulation is not rounding the
accumulator at all: `sum`/`dot`, which is 63× closer to the exact total on the same loop. `fma` is
worth having for scalar cancellation — where an exact accumulator is not affordable and the product
must be rounded anyway — and `tests/test_fma.py` measures 1,999–2,000 of 2,000 cancelling triples
where it beats mul-then-add.

### Z arithmetic — the C implementation

`csrc/zarith.c` implements the ops above on fixed-size bignums instead of `Fraction`, and must agree
with this document bit for bit (`tests/test_c_zarith.py`). Two details are normative for any other
implementation:

- **Operands are split exactly.** A code decodes to `(sign, m, e)` with `x = sign · m · 2^e`, where
  `m` is 21–23 bits in the small and large modes and up to 29 bits plus `2^k` in the zone. No
  double, no rounding happens on the way in.
- **Rounding happens once**, on the exact result, by nearest-even. For division the remainder is kept
  as a sticky bit so a tie is still a tie; for `dot`/`sum` the accumulation is fixed point at `2^-294`
  (the smallest product of two Z values), and one rounding happens at the end.

A reserved (non-canonical) code is read the way `decode` reads it — pinned to the top of its mode —
before the operation, so `add(0x0FE00000, 0)` returns the canonical code for `1 - 2^-22`.

### Z arithmetic (v0.16.0, normative)

Every operation is **exact-then-round**: the operands are decoded to exact dyadic rationals, the
operation is performed exactly, and the single result is rounded through the encoder above
(nearest, ties to even). There is no fused step and no double intermediate, so the following holds
for every member and every pair of representable operands:

| operation | result | bound |
|---|---|---|
| `add(a,b)`, `sub(a,b)` | correctly rounded `a ± b` | `\|err\| <= 0.5 ulp(result)` |
| `mul(a,b)`, `div(a,b)` | correctly rounded `a × b`, `a ÷ b` | `\|err\| <= 0.5 ulp(result)` |
| `sum(xs)`, `dot(xs,ys)` | correctly rounded exact sum / dot product | `\|err\| <= 0.5 ulp(result)`, **independent of n** |

`ulp` is the member's own grid spacing at the result (`ZFormat.ulp`), not the double's. The
`dot`/`sum` bound is the property a naive loop does not have: `dot_naive` rounds every product and
every partial sum, so its error grows with the length; `dot` rounds once. `tests/test_z_arithmetic.py`
measures both.

Special values, in round-to-nearest:

* `inf + (-inf)`, `inf - inf`, `0 × inf`, `0 ÷ 0`, `inf ÷ inf` → NaN (`0x60000000`).
* `x ÷ ±0` with `x != 0` → `±inf`; `inf ÷ x` → `±inf`; `x ÷ ±inf` → `±0` with the sign of the
  quotient.
* `(+0) + (-0) = +0`; `(-0) + (-0) = -0`; `(-0) × (-1) = +0`; `x - x = +0` for finite `x`.
* Overflow (`|result| >= 2^128`) → `±inf`. Underflow rounds to the smallest subnormal or to
  `±0`, never to a denormal flush.

Not defined here: fused multiply-add, and any arithmetic on the C side. `csrc/zfamily.c` is the
codec only; the arithmetic above lives in `modules/numeric/zfamily.py` and is the reference. A C
port must reproduce these codes bit for bit before it may be called a second implementation.
