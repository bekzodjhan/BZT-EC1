"""P24 — IEEE binary32, implemented exactly (the oracle for every float comparison).

Encoding is done from a `Fraction` with round-half-to-even; no `float` conversion happens on
the way in or out, so a value such as 0.1 is rounded once, not twice.
"""
from __future__ import annotations

import math
from fractions import Fraction

from core import EncodeError, Format, FormatInfo, InvalidCode
from core.format import to_fraction

SIGN = 1 << 31
EXP_SHIFT = 23
FRAC_MASK = (1 << 23) - 1
BIAS = 127
SUB_SCALE = 149                     # subnormals are m * 2**-149
MAX_FINITE = Fraction((1 << 24) - 1) * (1 << 104)   # (2 - 2**-23) * 2**127
OVERFLOW_EDGE = Fraction((1 << 25) - 1) * (1 << 103)          # 2**128 - 2**103


def _floor_log2(a: Fraction) -> int:
    n, d = a.numerator, a.denominator
    e = n.bit_length() - d.bit_length()
    if Fraction(1 << e if e >= 0 else 1, 1 if e >= 0 else 1 << -e) > a:
        e -= 1
    elif Fraction(1 << (e + 1) if e + 1 >= 0 else 1, 1 if e + 1 >= 0 else 1 << -(e + 1)) <= a:
        e += 1
    return e


def _round_half_even(v: Fraction) -> int:
    q, r = divmod(v.numerator, v.denominator)
    twice = 2 * r
    if twice > v.denominator or (twice == v.denominator and q & 1):
        q += 1
    return q


class P24(Format):
    def to_float(self, code: int) -> float:
        v = self.decode(code)
        if v == 0 and isinstance(code, int) and code & SIGN:
            return -0.0
        return super().to_float(code)

    info = FormatInfo(
        name="p24", version="1.0", bits=32, kind="float",
        layout=(("sign", 31, 31), ("exponent", 30, 23), ("fraction", 22, 0)),
        domain="0, 2**-149 .. (2 - 2**-23)*2**127",
        specials=("+0", "-0", "+inf", "-inf", "nan", "subnormal"),
        status="baseline",
        notes="IEEE 754 binary32, used as the oracle: 24-bit significand, 8-bit exponent.",
    )

    def encode(self, value) -> int:
        if isinstance(value, float) and not math.isfinite(value):
            if value != value:
                return 0x7FC00000
            return (SIGN if value < 0 else 0) | 0x7F800000
        x = to_fraction(value)
        neg_zero = (isinstance(value, float) and x == 0 and math.copysign(1.0, value) < 0)
        if isinstance(value, str) and x == 0 and value.strip().startswith("-"):
            neg_zero = True
        sign = SIGN if (x < 0 or (x == 0 and neg_zero)) else 0
        a = abs(x)
        if a == 0:
            return sign
        if a >= OVERFLOW_EDGE:
            return sign | 0x7F800000
        if a < Fraction(1, 1 << 126):
            m = _round_half_even(a * (1 << SUB_SCALE))
            if m == 0:
                return sign
            if m >= 1 << 23:                       # rounded up to the smallest normal
                return sign | (1 << EXP_SHIFT)
            return sign | m
        e = _floor_log2(a)
        m = _round_half_even(a / Fraction(2) ** e * (1 << 23))
        if m == 1 << 24:
            m >>= 1
            e += 1
        efield = e + BIAS
        if efield >= 255:
            return sign | 0x7F800000
        return sign | (efield << EXP_SHIFT) | (m - (1 << 23))

    def decode(self, code: int):
        if not 0 <= code <= 0xFFFFFFFF:
            raise InvalidCode(f"{code} is not a 32-bit code")
        sign = -1 if code & SIGN else 1
        efield = (code >> EXP_SHIFT) & 0xFF
        frac = code & FRAC_MASK
        if efield == 0xFF:
            if frac == 0:
                return "inf" if sign > 0 else "-inf"
            return "nan"
        if efield == 0:
            return sign * Fraction(frac, 1 << SUB_SCALE)
        return sign * Fraction((1 << 23) | frac, 1) * Fraction(2) ** (efield - BIAS - 23)

    def ulp(self, value):
        x = to_fraction(value)
        a = abs(x)
        if a == 0:
            return Fraction(1, 1 << 149)
        if a < Fraction(1, 1 << 126):
            return Fraction(1, 1 << 149)
        e = _floor_log2(a)
        return Fraction(2) ** (e - 23)

    def capabilities(self) -> dict:
        d = super().capabilities()
        d.update({"exact_decode": True, "dyadic": True, "arithmetic": True})
        return d


P24_FORMAT = P24()
