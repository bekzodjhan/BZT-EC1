"""posit32 (es = 2) — the tapered-precision baseline.

Ported from BZT-CE32-bit21-bit24 (`bzt_ce32/posit.py`), validated there against the published
posit8/posit16 tables and the standard's anchors. Kept as a baseline, not as a product: it has
no infinity, one NaN (`0x80000000`), and 2 bits of regime overhead on every value.
"""
from __future__ import annotations

import math

from core import Format, FormatInfo, InvalidCode
from core.format import SPECIAL_NAN, to_fraction

from .engine import posit as engine


class Posit32(Format):
    info = FormatInfo(
        name="posit32", version="1.0", bits=32, kind="posit",
        layout=(("sign", 31, 31), ("regime", 30, 1), ("exponent", 30, 1),
                ("fraction", 30, 0)),
        domain="7.5e-37 .. 1.33e36 (es = 2)",
        specials=("+0", "nan"),
        status="baseline",
        notes="no infinity, no signed zero; 0x80000000 is NaR; regime length is data-dependent.",
    )

    def encode(self, value) -> int:
        return engine.encode_frac(to_fraction(value))

    def decode(self, code: int):
        if not 0 <= code <= 0xFFFFFFFF:
            raise InvalidCode(f"{code} is not a 32-bit code")
        v = engine.decode_frac(code)
        if isinstance(v, float):
            if math.isnan(v):
                return SPECIAL_NAN
            if math.isinf(v):
                return "inf" if v > 0 else "-inf"
            return to_fraction(v)
        return v


POSIT32 = Posit32()
