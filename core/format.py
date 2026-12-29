"""The one interface every format implements.

    fmt = get("a21h14")
    code = fmt.encode("1.0000001")      # -> int
    value = fmt.decode(code)            # -> Fraction, or "inf" / "-inf" / "nan"

Finite values decode to `Fraction` (exact, never float). Specials decode to the strings
"inf", "-inf", "nan" so results are JSON-serialisable and comparable without float.
"""
from __future__ import annotations

import math
from abc import ABC, abstractmethod
from dataclasses import dataclass
from decimal import Decimal
from fractions import Fraction

from .errors import InvalidCode, UnsupportedValue

SPECIAL_INF = "inf"
SPECIAL_NINF = "-inf"
SPECIAL_NAN = "nan"
SPECIALS = (SPECIAL_INF, SPECIAL_NINF, SPECIAL_NAN)


def to_fraction(value) -> Fraction:
    """Exact rational for int / Fraction / Decimal / str / finite float.

    A float is converted through `as_integer_ratio`, i.e. its exact binary value — never
    through its decimal repr.
    """
    if isinstance(value, Fraction):
        return value
    if isinstance(value, bool):
        raise UnsupportedValue("bool is not a numeric value")
    if isinstance(value, int):
        return Fraction(value)
    if isinstance(value, str):
        text = value.strip()
        try:
            return Fraction(text)
        except (ValueError, ZeroDivisionError) as exc:
            raise UnsupportedValue(f"cannot parse {value!r} as a number") from exc
    if isinstance(value, Decimal):
        if not value.is_finite():
            raise UnsupportedValue(f"non-finite Decimal {value!r}")
        return Fraction(value)
    if isinstance(value, float):
        if not math.isfinite(value):
            raise UnsupportedValue(f"non-finite float {value!r}")
        return Fraction(*value.as_integer_ratio())
    raise UnsupportedValue(f"unsupported type {type(value).__name__}")


@dataclass(frozen=True)
class FormatInfo:
    """Static description of a format. `layout` is (field, high_bit, low_bit)."""

    name: str
    version: str
    bits: int
    kind: str
    layout: tuple[tuple[str, int, int], ...]
    domain: str
    specials: tuple[str, ...]
    status: str                     # "accept" | "experimental" | "baseline"
    notes: str = ""

    def as_dict(self) -> dict:
        return {
            "name": self.name,
            "version": self.version,
            "bits": self.bits,
            "kind": self.kind,
            "layout": [{"field": f, "high": h, "low": lo, "width": h - lo + 1}
                       for f, h, lo in self.layout],
            "domain": self.domain,
            "specials": list(self.specials),
            "status": self.status,
            "notes": self.notes,
        }


class Format(ABC):
    """Encode / decode / validate, plus the metadata the registry and CLI need."""

    info: FormatInfo

    @property
    def name(self) -> str:
        return self.info.name

    @property
    def max_code(self) -> int:
        return (1 << self.info.bits) - 1

    # ---- required ---------------------------------------------------------
    @abstractmethod
    def encode(self, value) -> int:
        """Value (str/int/Fraction/Decimal/float) -> code."""

    @abstractmethod
    def decode(self, code: int):
        """Code -> Fraction, or "inf" / "-inf" / "nan"."""

    # ---- provided ---------------------------------------------------------
    def to_float(self, code: int) -> float:
        v = self.decode(code)
        if v == SPECIAL_NAN:
            return math.nan
        if v == SPECIAL_INF:
            return math.inf
        if v == SPECIAL_NINF:
            return -math.inf
        return float(v)

    def validate(self, code: int) -> bool:
        if not isinstance(code, int) or isinstance(code, bool):
            return False
        if code < 0 or code > self.max_code:
            return False
        try:
            self.decode(code)
        except InvalidCode:
            return False
        return True

    def roundtrip(self, value):
        return self.decode(self.encode(value))

    def ulp(self, value) -> Fraction | None:
        """Width of the value's own quantization interval, or None when the format cannot say.

        `code + 1` is *not* a valid ULP for a format whose code order differs from its value
        order (A21H orders by class, then payload), so a format that knows its grid reports it
        here. `core.metrics.ulp_error` falls back to the neighbour-code estimate only when this
        returns None.
        """
        return None

    def capabilities(self) -> dict:
        caps = self.info.specials
        return {
            "exact_decode": True,
            "signed_zero": "+0" in caps and "-0" in caps,
            "infinity": "+inf" in caps,
            "nan": "nan" in caps,
            "subnormal": "subnormal" in caps,
            "dyadic": False,
            "arithmetic": False,
        }

    def describe(self) -> dict:
        d = self.info.as_dict()
        d["capabilities"] = self.capabilities()
        return d

    def __repr__(self) -> str:
        return f"<{type(self).__name__} {self.name} {self.info.bits}-bit>"
