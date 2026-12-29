"""Block floating point: one shared exponent per block, fixed mantissa bits.

The simplest lossy scheme that a numeric format competes with, and the one that actually ships
in tensor hardware (MX formats, shared-exponent blocks). Error is *absolute within a block*, like
A21H's ring class, but the block is chosen by position, not by the value's distance to an integer.
"""
from __future__ import annotations

from fractions import Fraction

from core.format import to_fraction


def quantize_block(values, block: int = 16, mantissa_bits: int = 8) -> tuple[list[Fraction], float]:
    """Quantize with a per-block shared exponent; returns (values, bits per value)."""
    out: list[Fraction] = []
    for start in range(0, len(values), block):
        chunk = [to_fraction(v) for v in values[start:start + block]]
        peak = max((abs(v) for v in chunk), default=Fraction(0))
        if peak == 0:
            out.extend(Fraction(0) for _ in chunk)
            continue
        e = peak.numerator.bit_length() - peak.denominator.bit_length()
        while Fraction(2) ** e > peak:
            e -= 1
        step = Fraction(2) ** (e - mantissa_bits)
        for v in chunk:
            q = v / step
            q = Fraction(round(q)) if q.denominator != 1 else q
            out.append(q * step)
    bits = mantissa_bits + 1 + 8.0 / block      # mantissa + sign + shared exponent per block
    return out, bits
