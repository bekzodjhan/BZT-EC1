"""The Z family — 32-bit formats that spend their budget on one absolute-accuracy zone.

A Z format has three modes that partition the positive line, so the code order *is* the value
order over the whole space (NaN excepted):

    bit 31      sign
    bits 30..29 mode      00 = [0, 1)            float-like, 21-bit significand
                          01 = [1, 2^m)          fixed point, grid 2^-k
                          10 = [2^m, 2^128)      float-like, 22-bit significand
                          11 = NaN

The zone is the point of the design: `(2^m - 1) * 2^k <= 2^29` payload codes buy absolute error
`2^-(k+1)` on `[1, 2^m)`. That is the whole trade — a wider zone at the same payload means a
coarser grid, and `proofs/limits.md` shows why the trade cannot be avoided.

Registered members (all in `results/design_space.csv`):

    z4    m=2, k=27   absolute 2^-28 on [1,4)      the finest absolute grid here
    z16   m=4, k=25   absolute 2^-26 on [1,16)     four binades, 8x finer than A21H
    z64   m=6, k=23   absolute 2^-24 on [1,64)     six binades, 8x finer than A21H
    z128  m=7, k=22   absolute 2^-23 on [1,128)    A21H's zone accuracy, O(1) encode

Why three: the zone width that wins depends on where the data lives, and no single width wins
everywhere (`proofs/limits.md` Theorem 2). The selector picks the member; the family makes the
choice available.
"""
from __future__ import annotations

import math
from fractions import Fraction

from core import EncodeError, Format, FormatInfo, InvalidCode
from core.format import to_fraction

SIGN = 1 << 31
MODE_SMALL = 0
MODE_ZONE = 1
MODE_LARGE = 2
MODE_NAN = 3

SMALL_M = 21                     # significand bits in mode 00
SMALL_BIAS = 127
LARGE_M = 22                     # significand bits in mode 10
PAYLOAD = 29
ZONE_CAPACITY = 1 << PAYLOAD
NAN_CODE = MODE_NAN << 29        # 0x60000000: the only NaN the encoder emits


def _is_negative_zero(value) -> bool:
    if isinstance(value, float):
        return math.copysign(1.0, value) < 0
    if isinstance(value, str):
        return value.strip().startswith("-")
    return False


def _round_half_even(value: Fraction) -> int:
    q, r = divmod(value.numerator, value.denominator)
    twice = 2 * r
    if twice > value.denominator or (twice == value.denominator and q & 1):
        q += 1
    return q


def _floor_log2(value: Fraction) -> int:
    """floor(log2(value)) for value > 0, exactly."""
    n, d = value.numerator, value.denominator
    e = n.bit_length() - d.bit_length()
    if e >= 0:
        if n < (d << e):
            e -= 1
    elif (n << -e) < d:
        e -= 1
    return e


class ZFormat(Format):
    """A Z member with zone [1, 2^m) on a 2^-k grid."""

    def __init__(self, name: str, m: int, k: int):
        steps = ((1 << m) - 1) << k
        if steps > ZONE_CAPACITY:
            raise ValueError(f"z{m} at 2^-{k} needs {steps} codes, the payload holds {ZONE_CAPACITY}")
        self.m = m
        self.k = k
        self.zone_steps = steps
        self.zone_top = Fraction(1 << m)
        self.info = FormatInfo(
            name=name, version="1.0", bits=32, kind="adaptive",
            layout=(("sign", 31, 31), ("mode", 30, 29),
                    ("small E", 28, 21), ("small m", 20, 0),
                    ("zone p", 28, 0),
                    ("large E", 28, 22), ("large m", 21, 0)),
            domain=f"[-2^128, 2^128), absolute error 2^-{k + 1} on [1,{1 << m}), "
                   f"relative 2^-22 on [0,1) and 2^-23 on [{1 << m},2^128)",
            specials=("+0", "-0", "+inf", "-inf", "nan", "subnormal"),
            status="experimental",
            notes=f"zone [1,{1 << m}) on a 2^-{k} grid; code order is value order.",
        )

    # ---- decode ---------------------------------------------------------------------------
    def decode(self, code: int):
        if not 0 <= code <= 0xFFFFFFFF:
            raise InvalidCode(f"{code} is not a 32-bit code")
        negative = bool(code & SIGN)
        mode = (code >> 29) & 3
        payload = code & (ZONE_CAPACITY - 1)
        sign = -1 if negative else 1

        if mode == MODE_NAN:
            return "nan"
        if mode == MODE_ZONE:
            p = min(payload, self.zone_steps - 1)
            return Fraction(sign) * (1 + Fraction(p, 1 << self.k))
        if mode == MODE_SMALL:
            e = payload >> SMALL_M
            m = payload & ((1 << SMALL_M) - 1)
            if e >= SMALL_BIAS:
                # Non-canonical: pin to the top of the mode, not to a value in the middle, or the
                # code order stops being the value order.
                return Fraction(sign) * (1 - Fraction(1, 1 << (SMALL_M + 1)))
            if e == 0:
                return Fraction(sign * m, 1 << (SMALL_BIAS + SMALL_M - 1))
            return Fraction(sign) * Fraction((1 << SMALL_M) + m,
                                             1 << SMALL_M) * Fraction(2) ** (e - SMALL_BIAS)
        e = payload >> LARGE_M
        m = payload & ((1 << LARGE_M) - 1)
        if e > 127 - self.m:
            return "-inf" if negative else "inf"
        return Fraction(sign) * Fraction((1 << LARGE_M) + m,
                                         1 << LARGE_M) * Fraction(2) ** (e + self.m)

    # ---- encode ---------------------------------------------------------------------------
    def encode(self, value) -> int:
        if isinstance(value, float) and not math.isfinite(value):
            if value != value:
                return MODE_NAN << 29
            return self._inf_code(value < 0)
        x = to_fraction(value)
        negative = x < 0 or (x == 0 and _is_negative_zero(value))
        a = -x if negative else x
        if a == 0:
            return SIGN if negative else 0
        if a >= Fraction(2) ** 128:
            return self._inf_code(negative)
        if a < 1:
            code = self._encode_small(a)
        elif a < self.zone_top:
            code = self._encode_zone(a)
        else:
            code = self._encode_large(a)
        return code | (SIGN if negative else 0)

    def _inf_code(self, negative: bool) -> int:
        return (MODE_LARGE << 29) | ((128 - self.m) << LARGE_M) | (SIGN if negative else 0)

    def _encode_small(self, a: Fraction) -> int:
        e = _floor_log2(a) + SMALL_BIAS
        if e <= 0:
            m = _round_half_even(a * (1 << (SMALL_BIAS + SMALL_M - 1)))
            if m >= (1 << SMALL_M):
                return 1 << SMALL_M
            return m
        m = _round_half_even((a / Fraction(2) ** (e - SMALL_BIAS) - 1) * (1 << SMALL_M))
        if m == (1 << SMALL_M):
            e, m = e + 1, 0
        if e >= SMALL_BIAS:
            return MODE_ZONE << 29
        return (e << SMALL_M) | m

    def _encode_zone(self, a: Fraction) -> int:
        p = _round_half_even((a - 1) * (1 << self.k))
        if p >= self.zone_steps:
            return self._encode_large(self.zone_top)
        return (MODE_ZONE << 29) | p

    def _encode_large(self, a: Fraction) -> int:
        e = _floor_log2(a) - self.m
        if e > 127 - self.m:
            return self._inf_code(False)
        m = _round_half_even((a / Fraction(2) ** (e + self.m) - 1) * (1 << LARGE_M))
        if m == (1 << LARGE_M):
            e, m = e + 1, 0
        if e > 127 - self.m:
            return self._inf_code(False)
        return (MODE_LARGE << 29) | (e << LARGE_M) | m

    # ---- helpers --------------------------------------------------------------------------
    def ulp(self, value):
        x = to_fraction(value)
        a = -x if x < 0 else x
        if a == 0:
            return Fraction(1, 1 << (SMALL_BIAS + SMALL_M - 1))
        if a < 1:
            if a < Fraction(2) ** -126:
                return Fraction(1, 1 << (SMALL_BIAS + SMALL_M - 1))
            return Fraction(2) ** (_floor_log2(a) - SMALL_M)
        if a < self.zone_top:
            return Fraction(1, 1 << self.k)
        return Fraction(2) ** (_floor_log2(a) - LARGE_M)

    # ---- arithmetic --------------------------------------------------------------------
    # Exact-then-round: the operands are decoded to Fractions, the operation is performed
    # exactly, and the result is rounded once through `encode` (round-half-even). Every op is
    # therefore correctly rounded, and |result - exact| <= 0.5 ulp of the result. `dot` and
    # `sum` round once at the end, so their error does not grow with the length of the sum.
    def _split(self, code: int):
        """(kind, sign, value) for a 32-bit code; kind is 'nan', 'inf' or 'num'."""
        code &= 0xFFFFFFFF
        sign = code >> 31
        value = self.decode(code)
        if value == "nan":
            return "nan", sign, None
        if value in ("inf", "-inf"):
            return "inf", sign, None
        return "num", sign, value

    def _nan(self) -> int:
        return NAN_CODE

    def _inf(self, sign: int) -> int:
        return self._inf_code(bool(sign))

    def _zero(self, sign: int) -> int:
        return (sign << 31) & 0xFFFFFFFF

    def _round_or_inf(self, value: Fraction, sign: int) -> int:
        if value == 0:
            return self._zero(sign)
        try:
            return self.encode(value)
        except EncodeError:
            return self._inf(1 if value < 0 else 0)

    def neg(self, code: int) -> int:
        return (code ^ 0x80000000) & 0xFFFFFFFF

    def add(self, a: int, b: int) -> int:
        ka, sa, va = self._split(a)
        kb, sb, vb = self._split(b)
        if ka == "nan" or kb == "nan":
            return self._nan()
        if ka == "inf" and kb == "inf":
            return self._nan() if sa != sb else self._inf(sa)
        if ka == "inf":
            return self._inf(sa)
        if kb == "inf":
            return self._inf(sb)
        total = va + vb
        # (+0) + (-0) = +0 in round-to-nearest; only (-0) + (-0) keeps the sign
        return self._round_or_inf(total, sa & sb if total == 0 else 0)

    def sub(self, a: int, b: int) -> int:
        return self.add(a, self.neg(b))

    def mul(self, a: int, b: int) -> int:
        ka, sa, va = self._split(a)
        kb, sb, vb = self._split(b)
        sign = sa ^ sb
        if ka == "nan" or kb == "nan":
            return self._nan()
        if ka == "inf" or kb == "inf":
            other = vb if ka == "inf" else va
            if other == 0:
                return self._nan()
            return self._inf(sign)
        return self._round_or_inf(va * vb, sign)

    def div(self, a: int, b: int) -> int:
        ka, sa, va = self._split(a)
        kb, sb, vb = self._split(b)
        sign = sa ^ sb
        if ka == "nan" or kb == "nan":
            return self._nan()
        if ka == "inf" and kb == "inf":
            return self._nan()
        if ka == "inf":
            return self._inf(sign)
        if kb == "inf":
            return self._zero(sign)
        if vb == 0:
            return self._nan() if va == 0 else self._inf(sign)
        return self._round_or_inf(Fraction(va, vb), sign)

    def fma(self, a: int, b: int, c: int) -> int:
        """a*b + c with a single rounding: one exact product, one exact add, one round.

        `dot` already rounds once over the whole sum, which is stronger. This exists for the case
        where the 768-bit exact accumulator is not affordable and the loop has to round per step:
        `fma` halves that per-step error (<= 0.5 ulp instead of <= 1 ulp for mul-then-add).
        """
        ka, sa, va = self._split(a)
        kb, sb, vb = self._split(b)
        kc, sc, vc = self._split(c)
        if ka == "nan" or kb == "nan" or kc == "nan":
            return self._nan()
        ps = sa ^ sb
        if ka == "inf" or kb == "inf":
            if ka == "inf" and kb == "num" and vb == 0:
                return self._nan()
            if kb == "inf" and ka == "num" and va == 0:
                return self._nan()
            if kc == "inf" and sc != ps:
                return self._nan()
            return self._inf(ps)
        if kc == "inf":
            return self._inf(sc)
        total = va * vb + vc
        return self._round_or_inf(total, ps & sc if total == 0 else 0)

    def sum(self, codes) -> int:
        """Exact sum, one rounding at the end."""
        total = Fraction(0)
        inf_sign = None
        for code in codes:
            kind, sign, value = self._split(code)
            if kind == "nan":
                return self._nan()
            if kind == "inf":
                if inf_sign is None:
                    inf_sign = sign
                elif inf_sign != sign:
                    return self._nan()
                continue
            total += value
        if inf_sign is not None:
            return self._inf(inf_sign)
        return self._round_or_inf(total, 0)

    def dot(self, xs, ys) -> int:
        """Exact dot product, one rounding at the end: the error does not grow with n."""
        total = Fraction(0)
        inf_sign = None
        for a, b in zip(xs, ys):
            ka, sa, va = self._split(a)
            kb, sb, vb = self._split(b)
            sign = sa ^ sb
            if ka == "nan" or kb == "nan":
                return self._nan()
            if ka == "inf" or kb == "inf":
                other = vb if ka == "inf" else va
                if other == 0:
                    return self._nan()
                if inf_sign is None:
                    inf_sign = sign
                elif inf_sign != sign:
                    return self._nan()
                continue
            total += va * vb
        if inf_sign is not None:
            return self._inf(inf_sign)
        return self._round_or_inf(total, 0)

    def dot_naive(self, xs, ys) -> int:
        """Per-step rounding, for measuring what exact accumulation buys."""
        acc = self._zero(0)
        for a, b in zip(xs, ys):
            acc = self.add(acc, self.mul(a, b))
        return acc

    def capabilities(self) -> dict:
        d = super().capabilities()
        d.update({"dyadic": True, "arithmetic": True, "zone": [1, 1 << self.m],
                  "significand_bits": LARGE_M, "zone_absolute_error": 2.0 ** -(self.k + 1),
                  "code_order_is_value_order": True})
        return d


Z4 = ZFormat("z4", m=2, k=27)
Z16 = ZFormat("z16", m=4, k=25)
Z64 = ZFormat("z64", m=6, k=23)
Z128 = ZFormat("z128", m=7, k=22)
MEMBERS = (Z4, Z16, Z64, Z128)
