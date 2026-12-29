"""Exact accumulation and correctly rounded arithmetic over any dyadic format.

The whole point of a dyadic format (P24, A21H, Q16.16) is that every finite value is
`p * 2**-k`. A sum of such values is a sum of integers once you fix the scale, so it can be
accumulated without any rounding at all:

    acc = ExactSum()
    for a, b in zip(xs, ys):
        acc.add_product_codes(fmt, a, b)
    total = acc.value            # Fraction, exact

`add_codes` / `mul_codes` then round once, at the end, with the format's own nearest-even
rule — the definition of a correctly rounded operation.

A21H v1.4 is the interesting case: hull-ring values reach 2**-33, which no 2**-23-grid
accumulator can hold. `dyadic()` reports the real exponent, so the bins are exact for every
code. (The BZT-CE32 v1.3 code read binary32 fields here and silently returned a wrong
rational for A21H codes — finding F-A16. `tests/test_regression_fa16.py` keeps that fixed.)
"""
from __future__ import annotations

from fractions import Fraction

from core import EncodeError, UnsupportedValue
from core.format import SPECIALS, Format, to_fraction


class ExactSum:
    """Exact sum of dyadic values, one integer bin per exponent."""

    __slots__ = ("_bins", "_other", "n", "nan", "pos_inf", "neg_inf")

    def __init__(self) -> None:
        self._bins: dict[int, int] = {}
        self._other = Fraction(0)
        self.n = 0
        self.nan = False
        self.pos_inf = 0
        self.neg_inf = 0

    # ---- feeding ----------------------------------------------------------
    def add_fraction(self, value) -> "ExactSum":
        x = to_fraction(value)
        d = x.denominator
        if d & (d - 1) == 0:             # denominator is a power of two -> a bin
            k = d.bit_length() - 1
            self._bins[k] = self._bins.get(k, 0) + x.numerator
        else:
            self._other += x
        self.n += 1
        return self

    def add_dyadic(self, sign: int, p: int, k: int) -> "ExactSum":
        self._bins[k] = self._bins.get(k, 0) + sign * p
        self.n += 1
        return self

    def add_code(self, fmt: Format, code: int) -> "ExactSum":
        d = _dyadic(fmt, code)
        if d is None:
            raise UnsupportedValue(f"{fmt.name} code {code:#010x} is not a finite dyadic value")
        return self.add_dyadic(*d)

    def add_product_codes(self, fmt: Format, ca: int, cb: int) -> "ExactSum":
        da = _dyadic(fmt, ca)
        db = _dyadic(fmt, cb)
        if da is None or db is None:
            raise UnsupportedValue("product of a special value")
        sa, pa, ka = da
        sb, pb, kb = db
        return self.add_dyadic(sa * sb, pa * pb, ka + kb)

    def add_special(self, kind: str) -> "ExactSum":
        if kind == "nan":
            self.nan = True
        elif kind == "inf":
            self.pos_inf += 1
        elif kind == "-inf":
            self.neg_inf += 1
        self.n += 1
        return self

    # ---- reading ----------------------------------------------------------
    @property
    def value(self):
        """Exact total: a Fraction, or the strings "nan" / "inf" / "-inf"."""
        if self.nan or (self.pos_inf and self.neg_inf):
            return "nan"
        if self.pos_inf:
            return "inf"
        if self.neg_inf:
            return "-inf"
        if not self._bins:
            return self._other
        kmax = max(self._bins)
        total = sum(p << (kmax - k) for k, p in self._bins.items())
        return self._other + Fraction(total, 1 << kmax)

    def __float__(self) -> float:
        v = self.value
        return float("nan") if v == "nan" else (float("inf") if v == "inf" else
                                                (-float("inf") if v == "-inf" else float(v)))


def _dyadic(fmt: Format, code: int):
    """(sign, p, k) for a finite code, else None. Works for every dyadic format."""
    hook = getattr(fmt, "dyadic", None)
    if hook is not None:
        return hook(code)
    v = fmt.decode(code)
    if isinstance(v, str) and v in SPECIALS:
        return None
    x = to_fraction(v)
    k = x.denominator.bit_length() - 1
    if x.denominator != 1 << k:
        return None
    return (1 if x >= 0 else -1, abs(x.numerator), k)


def dot_codes(fmt: Format, codes_a, codes_b) -> Fraction | str:
    """Exact dot product of two code sequences in the same format."""
    if len(codes_a) != len(codes_b):
        raise ValueError("dot product of sequences of different length")
    acc = ExactSum()
    for ca, cb in zip(codes_a, codes_b):
        acc.add_product_codes(fmt, ca, cb)
    return acc.value


def dot_values(values_a, values_b) -> Fraction | str:
    """Exact dot product of two value sequences (str/int/Fraction/Decimal/float)."""
    if len(values_a) != len(values_b):
        raise ValueError("dot product of sequences of different length")
    acc = ExactSum()
    for a, b in zip(values_a, values_b):
        x = to_fraction(a)
        y = to_fraction(b)
        acc.add_fraction(x * y)
    return acc.value


def add_codes(fmt: Format, ca: int, cb: int) -> int:
    """Correctly rounded a + b: exact sum, then the format's nearest-even encode."""
    acc = ExactSum()
    acc.add_code(fmt, ca).add_code(fmt, cb)
    return _round(fmt, acc.value)


def mul_codes(fmt: Format, ca: int, cb: int) -> int:
    """Correctly rounded a * b."""
    acc = ExactSum()
    acc.add_product_codes(fmt, ca, cb)
    return _round(fmt, acc.value)


def _round(fmt: Format, value) -> int:
    if isinstance(value, str):
        if value == "nan":
            return fmt.encode(float("nan")) if "nan" in fmt.info.specials else 0
        return fmt.encode(float("inf") if value == "inf" else float("-inf"))
    try:
        return fmt.encode(value)
    except EncodeError:
        raise
