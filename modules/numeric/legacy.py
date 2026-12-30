"""Legacy A21 / A22 / A23 / A21_FIX / A21H-v1.3, registered so Python and C agree.

`csrc/exhaustive.c` can sweep seven format names, and the Python registry knew three of them
(finding F-A17): a C-only name was invisible to `bzt-ec1 exhaustive`, to `core.names()` and to
every cross-language check. These wrappers expose the engine's historical parameter sets through
the same `Format` interface as the accepted format, so the name sets can be compared by a test.

They are archival: nothing in the selector, the benchmarks or the paper uses them, and the engine
behind them is the same one A21H v1.4 uses. Registering them makes the two implementations
checkable against each other rather than merely coexisting.
"""
from __future__ import annotations

import math
from fractions import Fraction

from core import Format, FormatInfo, InvalidCode
from core.format import SPECIAL_INF, SPECIAL_NAN, SPECIAL_NINF, to_fraction

from .engine import a21 as engine

SIGN = 1 << 31


def _special(value: float):
    if math.isnan(value):
        return SPECIAL_NAN
    if math.isinf(value):
        return SPECIAL_INF if value > 0 else SPECIAL_NINF
    return None


class _Legacy(Format):
    """A thin `Format` face over one engine parameter set."""

    engine: object

    def encode(self, value) -> int:
        if isinstance(value, float):
            if _special(value) is not None:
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

    def dyadic(self, code: int):
        """(sign, p, k) with value = sign*p/2**k, derived from `decode` so it cannot drift."""
        v = self.decode(code)
        if isinstance(v, str):
            return None
        x = to_fraction(v)
        k = x.denominator.bit_length() - 1
        if x.denominator != 1 << k:
            return None
        return (1 if x >= 0 else -1, abs(x.numerator), k)

    def is_canonical(self, code: int) -> bool:
        v = self.decode(code)
        if isinstance(v, str):
            return code == self.encode(v)
        return self.encode(v) == code

    def ulp(self, value) -> Fraction | None:
        eng = self.engine
        x = abs(to_fraction(value))
        if x == 0:
            return Fraction(2) ** -(1 - eng.bias - eng.M)
        return Fraction(2) ** -eng.F if 1 <= x < eng.zone else None

    def capabilities(self) -> dict:
        d = super().capabilities()
        d.update({"dyadic": True, "zone": [1, self.engine.zone],
                  "significand_bits": self.engine.M})
        return d


class A21(_Legacy):
    engine = engine.A21
    info = FormatInfo(
        name="a21", version="1.3.0", bits=32, kind="adaptive",
        layout=(("sign", 31, 31), ("class", 30, 29), ("nucleus_or_exponent", 28, 21),
                ("payload", 20, 0)),
        domain="+-3.4e38, absolute-error zone [1,128)",
        specials=("+0", "-0", "+inf", "-inf", "nan", "subnormal"),
        status="legacy",
        notes="hull-only ring; superseded by a21h14, kept for the C/Python name parity check.",
    )


class A21Fix(_Legacy):
    engine = engine.A21_FIX
    info = FormatInfo(
        name="a21_fix", version="1.3.0", bits=32, kind="adaptive",
        layout=(("sign", 31, 31), ("class", 30, 29), ("nucleus_or_exponent", 28, 21),
                ("payload", 20, 0)),
        domain="+-3.4e38, absolute-error zone [1,128)",
        specials=("+0", "-0", "+inf", "-inf", "nan", "subnormal"),
        status="legacy",
        notes="uniform ring only; the ablation control for the hull grid.",
    )


class A22(_Legacy):
    engine = engine.A22
    info = FormatInfo(
        name="a22", version="1.3.0", bits=32, kind="adaptive",
        layout=(("sign", 31, 31), ("class", 30, 29), ("nucleus_or_exponent", 28, 22),
                ("payload", 21, 0)),
        domain="+-3.4e38, absolute-error zone [1,64)",
        specials=("+0", "-0", "+inf", "-inf", "nan", "subnormal"),
        status="legacy",
        notes="1 sign + 2 class + 7 exponent + 22 significand (the brief's A22 variant).",
    )


class A23(_Legacy):
    engine = engine.A23
    info = FormatInfo(
        name="a23", version="1.3.0", bits=32, kind="adaptive",
        layout=(("sign", 31, 31), ("class", 30, 29), ("nucleus_or_exponent", 28, 23),
                ("payload", 22, 0)),
        domain="+-3.4e38, absolute-error zone [1,32)",
        specials=("+0", "-0", "+inf", "-inf", "nan", "subnormal"),
        status="legacy",
        notes="1 sign + 2 class + 6 exponent + 23 significand (the brief's A23 variant).",
    )


class A21HV13(_Legacy):
    engine = engine.A21H
    info = FormatInfo(
        name="a21h", version="1.3.0", bits=32, kind="adaptive",
        layout=(("sign", 31, 31), ("class", 30, 29), ("nucleus_or_exponent", 28, 21),
                ("payload", 20, 0)),
        domain="+-3.4e38, absolute-error zone [1,128)",
        specials=("+0", "-0", "+inf", "-inf", "nan", "subnormal"),
        status="legacy",
        notes="v1.3 hybrid: class 10 is the uniform ring except payload 0, which is infinity.",
    )


LEGACY = (A21(), A21Fix(), A22(), A23(), A21HV13())

__all__ = ["LEGACY", "A21", "A21Fix", "A22", "A23", "A21HV13"]
