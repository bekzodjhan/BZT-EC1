"""Integer and minifloat quantizers (baselines, not BZT formats).

Two families:

* `IntQuant(bits, block=None)` -- symmetric affine quantization, per tensor or per block of
  `block` values (per-block scaling is what microscaling formats do).
* `FloatQuant(exp_bits, man_bits, bias=None, saturate=True)` -- a minifloat: fp16 (5,10),
  bfloat16 (8,7), fp8 e4m3 (4,3), fp4 e2m1 (2,1). Subnormals are supported; the top exponent
  is reserved for NaN and, with `saturate=True`, overflow saturates to the largest finite value
  (the e4m3fn / e2m1 behaviour) instead of producing infinity.

Encoding is done from an exact `Fraction` with round-half-to-even, so a measurement is not
polluted by a double rounding through binary64.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from fractions import Fraction

from core.format import to_fraction


def _floor_log2(a: Fraction) -> int:
    n, d = a.numerator, a.denominator
    e = n.bit_length() - d.bit_length()
    while Fraction(2) ** e > a:
        e -= 1
    while Fraction(2) ** (e + 1) <= a:
        e += 1
    return e


def _round_half_even(v: Fraction) -> int:
    q, r = divmod(v.numerator, v.denominator)
    twice = 2 * r
    if twice > v.denominator or (twice == v.denominator and q & 1):
        q += 1
    return q


class Quantizer:
    name: str = "quantizer"
    bits: float = 32.0

    def fit(self, values) -> "Quantizer":
        return self

    def encode(self, value) -> int:
        raise NotImplementedError

    def decode(self, code: int) -> Fraction:
        raise NotImplementedError

    def quantize(self, value, index: int = 0) -> Fraction:
        return self.decode(self.encode(value, index), index)

    def report(self, values) -> dict:
        abs_err, rel_err = [], []
        for i, x in enumerate(values):
            x = to_fraction(x)
            got = self.quantize(x, i)
            abs_err.append(abs(got - x))
            if x != 0:
                rel_err.append(abs(got - x) / abs(x))
        a = sorted(float(e) for e in abs_err)
        r = sorted(float(e) for e in rel_err)
        med = lambda s: s[len(s) // 2] if s else float("nan")
        return {
            "quantizer": self.name,
            "bits_per_value": self.bits,
            "max_abs": a[-1] if a else float("nan"),
            "median_abs": med(a),
            "max_rel": r[-1] if r else float("nan"),
            "median_rel": med(r),
        }


@dataclass
class IntQuant(Quantizer):
    """Symmetric affine quantization: q = round(x / scale), clipped to +-(2^(b-1) - 1)."""

    bits_: int = 8
    block: int | None = None
    name: str = ""
    bits: float = 0.0
    scale: float = 1.0
    _block_scales: list[float] = field(default_factory=list, repr=False)

    def __init__(self, bits: int = 8, block: int | None = None):
        self.bits_ = bits
        self.block = block
        self.name = f"int{bits}" + (f"_block{block}" if block else "")
        self.bits = float(bits) + (8.0 / block if block else 0.0)   # + shared exponent
        self.scale = 1.0
        self._block_scales = []

    def _scale_for(self, values) -> float:
        peak = max((abs(float(v)) for v in values), default=1.0) or 1.0
        return peak / ((1 << (self.bits_ - 1)) - 1)

    def fit(self, values) -> "IntQuant":
        values = list(values)
        if self.block:
            self._block_scales = [self._scale_for(values[i:i + self.block])
                                  for i in range(0, len(values), self.block)]
        else:
            self.scale = self._scale_for(values)
        return self

    def encode(self, value, index: int = 0) -> int:
        scale = (self._block_scales[index // self.block]
                 if self.block and self._block_scales else self.scale)
        q = _round_half_even(to_fraction(value) / to_fraction(scale))
        limit = (1 << (self.bits_ - 1)) - 1
        return max(-limit, min(limit, q))

    def decode(self, code: int, index: int = 0) -> Fraction:
        scale = (self._block_scales[index // self.block]
                 if self.block and self._block_scales else self.scale)
        return Fraction(code) * to_fraction(scale)

    def report(self, values) -> dict:
        out = super().report(values)
        out["scale"] = self.scale if not self.block else "per-block"
        return out


@dataclass
class FloatQuant(Quantizer):
    """Minifloat with `exp_bits` and `man_bits`, round-half-to-even, saturating.

    The NaN/overflow layout differs per family, so it is a parameter:

    * `nan_mode="ieee"`    -- the top exponent is reserved for inf/NaN (fp16, bfloat16).
    * `nan_mode="e4m3"`    -- every exponent is usable, the top *mantissa* of the top exponent
                              is NaN (OCP FP8 E4M3FN): max finite 448.
    * `nan_mode="e2m1"`    -- no NaN at all (OCP FP4 E2M1): max finite 6.

    Getting this wrong changes the saturation threshold by 2x, which is why it is explicit.
    """

    exp_bits: int = 8
    man_bits: int = 7
    nan_mode: str = "ieee"

    def __init__(self, exp_bits: int, man_bits: int, nan_mode: str = "ieee", name: str = ""):
        if nan_mode not in ("ieee", "e4m3", "e2m1"):
            raise ValueError(f"unknown nan_mode {nan_mode!r}")
        self.exp_bits = exp_bits
        self.man_bits = man_bits
        self.nan_mode = nan_mode
        self.bias = (1 << (exp_bits - 1)) - 1
        self.bits = float(exp_bits + man_bits + 1)
        self.name = name or f"f{exp_bits}m{man_bits}"

    @property
    def max_exp_field(self) -> int:
        if self.nan_mode == "ieee":
            return (1 << self.exp_bits) - 2
        return (1 << self.exp_bits) - 1

    @property
    def max_mantissa(self) -> int:
        if self.nan_mode == "e4m3":
            return (1 << self.man_bits) - 2
        return (1 << self.man_bits) - 1

    def max_finite(self) -> Fraction:
        m = (1 << self.man_bits) + self.max_mantissa
        return Fraction(m, 1 << self.man_bits) * Fraction(2) ** (self.max_exp_field - self.bias)

    def min_subnormal(self) -> Fraction:
        return Fraction(1, 1 << self.man_bits) * Fraction(2) ** (1 - self.bias)

    def quantize(self, value, index: int = 0) -> Fraction:
        x = to_fraction(value)
        if x == 0:
            return Fraction(0)
        sign = -1 if x < 0 else 1
        a = abs(x)
        if a >= self.max_finite():
            return sign * self.max_finite()
        e = _floor_log2(a)
        if e < 1 - self.bias:                                    # subnormal range
            m = _round_half_even(a / self.min_subnormal())
            if m == 0:
                return Fraction(0)
            return sign * Fraction(m) * self.min_subnormal()
        m = _round_half_even(a / (Fraction(2) ** e) * (1 << self.man_bits))
        if m == 1 << (self.man_bits + 1):
            m >>= 1
            e += 1
        if e - self.bias > self.max_exp_field - self.bias:        # overflow after rounding
            return sign * self.max_finite()
        if e - self.bias == self.max_exp_field - self.bias and m - (1 << self.man_bits) > self.max_mantissa:
            return sign * self.max_finite()
        return sign * Fraction(m, 1 << self.man_bits) * Fraction(2) ** e

    def encode(self, value, index: int = 0) -> int:
        q = self.quantize(value, index)
        return 0 if q == 0 else (1 if q > 0 else 0x80000000)

    def decode(self, code: int, index: int = 0) -> Fraction:
        return Fraction(0)


QUANTIZERS = {
    "int8": lambda: IntQuant(8),
    "int4": lambda: IntQuant(4),
    "int8_block32": lambda: IntQuant(8, block=32),
    "int4_block32": lambda: IntQuant(4, block=32),
    "fp16": lambda: FloatQuant(5, 10, name="fp16"),
    "bf16": lambda: FloatQuant(8, 7, name="bf16"),
    "fp8_e4m3": lambda: FloatQuant(4, 3, nan_mode="e4m3", name="fp8_e4m3"),
    "fp4_e2m1": lambda: FloatQuant(2, 1, nan_mode="e2m1", name="fp4_e2m1"),
}


def get_quantizer(name: str) -> Quantizer:
    try:
        return QUANTIZERS[name]()
    except KeyError:
        raise KeyError(f"unknown quantizer {name!r}; known: {', '.join(sorted(QUANTIZERS))}") from None
