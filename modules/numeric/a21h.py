"""BZT-A21H v1.4 — the adaptive format this ecosystem is built around.

Bit layout (32 bits)

    31      sign
    30..29  class      00 = hull ring, 01 = BODY, 10 = uniform ring, 11 = NaN
    28..21  exponent   BODY: biased by 127; E = 0xFF with m = 0 is +/-INF
    20..0   payload    BODY: 21-bit significand; ring: n (integer part) + r (fraction)

Inside [1,128) a value is `n + u` with the integer part `n` stored exactly, so the
quantization step is absolute (2**-23 on the uniform grid, down to 2**-33 near an integer)
instead of relative. Outside the zone the format is plain binary32 arithmetic with a 21-bit
significand. Every code decodes to exactly one value; the value set is closed under the
`dyadic` form, which is what makes exact accumulation possible.

Engine: `modules/numeric/engine/v14.py`, ported from BZT-CE32-bit21-bit24 v1.4.0.
"""
from __future__ import annotations

import math
from fractions import Fraction

from core import Format, FormatInfo, InvalidCode
from core.format import SPECIAL_INF, SPECIAL_NAN, SPECIAL_NINF, to_fraction

from .engine import v14 as engine

SIGN = 1 << 31
CLASS_SHIFT = 29


def _floor_log2(a: Fraction) -> int:
    n, d = a.numerator, a.denominator
    e = n.bit_length() - d.bit_length()
    while Fraction(2) ** e > a:
        e -= 1
    while Fraction(2) ** (e + 1) <= a:
        e += 1
    return e


def _special(value: float):
    if math.isnan(value):
        return SPECIAL_NAN
    if math.isinf(value):
        return SPECIAL_INF if value > 0 else SPECIAL_NINF
    return None


class _A21H(Format):
    def to_float(self, code: int) -> float:
        v = self.decode(code)
        if v == 0 and isinstance(code, int) and code & SIGN:
            return -0.0
        return super().to_float(code)

    engine = engine.A21H14

    def encode(self, value) -> int:
        if isinstance(value, float):
            sp = _special(value)
            if sp is not None:
                return self.engine.encode_frac(value)
            neg_zero = value == 0.0 and math.copysign(1.0, value) < 0
            return self.engine.encode_frac(value, negative_zero=neg_zero)
        x = to_fraction(value)
        neg_zero = isinstance(value, str) and value.strip().startswith("-") and x == 0
        return self.engine.encode_frac(x, negative_zero=neg_zero)

    def decode(self, code: int):
        if not isinstance(code, int) or isinstance(code, bool) or not 0 <= code <= 0xFFFFFFFF:
            raise InvalidCode(f"{code!r} is not a 32-bit code")
        v = self.engine.decode_frac(code)
        if isinstance(v, float):
            return _special(v)
        return v

    # ---- extras that make the format useful to the compute module ----------
    def dyadic(self, code: int):
        """(sign, p, k) with value = sign*p/2**k, or None for NaN / +/-INF."""
        self.decode(code)                      # range check
        return self.engine.dyadic(code)

    def is_canonical(self, code: int) -> bool:
        return self.engine.is_canonical(code)

    def ulp(self, value):
        """Exact local step: the finer of the two ring grids inside the zone, BODY outside."""
        x = to_fraction(value)
        a = abs(x)
        if a == 0:
            return Fraction(1, 1 << 147)
        uniform = Fraction(1, 1 << 22)
        if 1 <= a < self.engine.zone:
            n = a.numerator // a.denominator
            u = a - n
            d = min(u, 1 - u)
            if d == 0:
                # the smallest representable offset from an exact integer: hull level 31,
                # m = 1 (m = 0 is the reserved u = 0 code)
                return Fraction(2) ** -33 * (1 + Fraction(1, 1 << 16))
            g = -_floor_log2(d) - 2
            if g < 0:
                return uniform
            g = min(g, (1 << self.engine.hull_s) - 1)
            hull = Fraction(2) ** -(g + 2 + 16)
            return min(uniform, hull)
        e = _floor_log2(a)
        if e < 1 - 127:
            return Fraction(1, 1 << 147)
        return Fraction(2) ** (e - 21)

    def capabilities(self) -> dict:
        d = super().capabilities()
        d.update({"dyadic": True, "arithmetic": True, "zone": [1, self.engine.zone],
                  "significand_bits": self.engine.M})
        return d


class A21H14(_A21H):
    engine = engine.A21H14
    info = FormatInfo(
        name="a21h14", version="1.4.0", bits=32, kind="adaptive",
        layout=(("sign", 31, 31), ("class", 30, 29), ("exponent", 28, 21), ("payload", 20, 0)),
        domain="+-3.4e38 (5.6e-45 .. 3.4e38), absolute-error zone [1,128)",
        specials=("+0", "-0", "+inf", "-inf", "nan", "subnormal"),
        status="accept",
        notes="one meaning per code; class 10 is the uniform ring, +/-INF lives in BODY.",
    )


class A21H14N9(_A21H):
    engine = engine.A21H14_N9
    info = FormatInfo(
        name="a21h14_n9", version="1.4.0", bits=32, kind="adaptive",
        layout=(("sign", 31, 31), ("class", 30, 29), ("exponent", 29, 20), ("payload", 19, 0)),
        domain="+-3.4e38, absolute-error zone [1,512)",
        specials=("+0", "-0", "+inf", "-inf", "nan", "subnormal"),
        status="experimental",
        notes="E=10, M=19, N=9: wider zone, 19-bit significand. Not benchmarked for ML yet.",
    )


A21H = A21H14()
A21H_N9 = A21H14N9()


def sort_key(code: int) -> tuple[int, int]:
    """Total order over all 2**32 codes, exact, without float (bucket, signed magnitude)."""
    return engine.sort_key(code)
