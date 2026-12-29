"""Q16.16 — 32-bit fixed point, the classic embedded baseline.

16 integer bits and 16 fractional bits, range [-32768, 32768), step 2**-16. Out-of-range
values raise `EncodeError` instead of wrapping: silent wraparound is how fixed-point code
loses money.
"""
from __future__ import annotations

from fractions import Fraction

from core import EncodeError, Format, FormatInfo, InvalidCode
from core.format import to_fraction

SCALE = 1 << 16
MIN_Q = -(1 << 31)
MAX_Q = (1 << 31) - 1


def _round_half_even(v: Fraction) -> int:
    q, r = divmod(v.numerator, v.denominator)
    twice = 2 * r
    if twice > v.denominator or (twice == v.denominator and q & 1):
        q += 1
    return q


class Q1616(Format):
    info = FormatInfo(
        name="q1616", version="1.0", bits=32, kind="fixed",
        layout=(("integer", 31, 16), ("fraction", 15, 0)),
        domain="-32768 .. 32767.9999847412109375, step 2**-16",
        specials=(),
        status="baseline",
        notes="two's complement; no zero sign, no infinity, no NaN; overflow raises.",
    )

    def encode(self, value) -> int:
        x = to_fraction(value)
        q = _round_half_even(x * SCALE)
        if q < MIN_Q or q > MAX_Q:
            raise EncodeError(f"{float(x):.10g} is outside the Q16.16 domain")
        return q & 0xFFFFFFFF

    def decode(self, code: int):
        if not 0 <= code <= 0xFFFFFFFF:
            raise InvalidCode(f"{code} is not a 32-bit code")
        q = code - (1 << 32) if code & 0x80000000 else code
        return Fraction(q, SCALE)

    def ulp(self, value):
        return Fraction(1, SCALE)

    def capabilities(self) -> dict:
        d = super().capabilities()
        d.update({"dyadic": True, "arithmetic": True, "overflow": "raises"})
        return d


Q1616_FORMAT = Q1616()
