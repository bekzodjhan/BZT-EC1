# Format specification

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
| 20..0 | `payload` | BODY: 21-bit significand `m`; ring: `n` (5 bits, integer part) and `r` (16..22 bits, fraction index) |

**BODY** (`class = 01`), `E` in `1..254`:

```
value = (-1)^s * 2^(E-127) * (1 + m / 2^21)
```

**BODY subnormal** (`E = 0`): `value = (-1)^s * m * 2^-147`.
**BODY reserved** (`E = 0xFF`): every payload decodes to `+inf` (or `-inf`); this is
4,194,304 codes, all of them meaningful, none of them a hole.

**Ring** (`class = 00` hull grid, `class = 10` uniform grid), for `x = n + u`:

```
hull:     u = 2^-(g+2) * (1 + m/2^16),  g in 0..31, m in 0..2^16-1, plus u = 0 at r = 0
uniform:  u = r / 2^22,                 r in 0..2^22-1
```

The ring stores `n` exactly, so the quantization step is **absolute**: `2^-23` on the uniform
grid, down to `2^-49` near an integer on the hull grid.

**Specials**

| value | code |
|---|---|
| `+0` | `0x20000000` |
| `-0` | `0xA0000000` |
| `+inf` | `0x3FE00000` |
| `-inf` | `0xBFE00000` |
| NaN | any code with `class = 11` (canonical `0x7FFFFFFF`) |

**Tie-break** inside a grid: nearest value, then lowest class rank, then even payload LSB.

**Ordering**: `sort_key(code) = (bucket, +-|v| * 2^148)` is exact over all 2^32 codes without
float. `bucket` is `0` for `-inf`, `1` for negative finite, `2` for `+0`/`-0`, `3` for positive
finite, `4` for `+inf`, `5` for NaN.

**Worked example** — `1.0000001`:

```
encode -> 0x0049AD7F   (class 00, hull ring, g = 20)
decode -> 1099511737727 / 1099511627776 = 1.000000099999852
error  -> 1.48e-10  (binary32: 1.19e-8, i.e. 80x worse)
```

## 2. BZT-A21H N=9 (`a21h14_n9`) — EXPERIMENTAL

Same rules, `E = 10` bits, `M = 19`, `N = 9` (zone `[1,512)`), `F = 20`. Wider zone, 19-bit
significand. Registered and tested; not yet benchmarked for accuracy or ML.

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
