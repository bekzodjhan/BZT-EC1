"""An independent decoder, written from `docs/FORMAT_SPEC.md` alone.

Purpose (hypothesis H4, finding F-A17's deeper form): a second implementation that shares no code
with the engine must be able to reproduce every decoded value. If it cannot, either the spec is
ambiguous — which would make the format unverifiable by anyone else — or one of the two
implementations is wrong. Both are worth knowing.

Rules this module follows, deliberately:

* no import from `modules.numeric.engine`, `core.format` or any other project module;
* integer and `fractions.Fraction` arithmetic only, no floats;
* the formulas are transcribed from the normative text in `docs/FORMAT_SPEC.md` §1 and §2, not from
  the engine, so a disagreement points at the spec or at the engine in equal measure.

`tests/test_independent_decoder.py` compares it against `core.get(...).decode` over random codes
and over every boundary the spec names.
"""
from __future__ import annotations

from fractions import Fraction

NAN = "nan"
INF = "inf"
NINF = "-inf"


def _p2(k: int) -> Fraction:
    return Fraction(1 << k) if k >= 0 else Fraction(1, 1 << -k)


def _hull_u(r: int, K: int, hull_s: int) -> Fraction:
    """`u` for a hull-ring fraction code, from SPEC §1: side bit, then a mirrored `j`.

    Level `g` covers `d` in `[2^-(g+1), 2^-g)` with step `2^-(g+2) * 2^-m2`; `g` is stored in
    `hull_s` bits with 31 at the top, so the code order follows the value order on both halves.
    """
    if r == 0:
        return Fraction(0)
    side = r >> K
    j = r & ((1 << K) - 1)
    if side:
        j = (1 << K) - 1 - j
    m2 = K - hull_s
    g = (1 << hull_s) - 1 - (j >> m2)
    m = j & ((1 << m2) - 1)
    d = _p2(-(g + 2)) * (1 + Fraction(m, 1 << m2))
    return 1 - d if side else d


def decode_hybrid(code: int, *, E: int, M: int, N: int, F: int, bias: int, hull_s: int,
                  uniform: bool, one_class_bit: bool = False):
    """Decode one code of a hybrid format (SPEC §1 for `a21h14`, §2 for `a21h1*`).

    `uniform=True` selects the uniform-ring variant, `False` the hull-ring one, for the
    one-class-bit layouts where the class bit picks the grid.
    """
    sign = -1 if code >> 31 else 1
    if one_class_bit:
        cls = (code >> 30) & 1
        if cls == 0:                                    # BODY
            efield = (code >> M) & ((1 << E) - 1)
            m = code & ((1 << M) - 1)
            if efield == (1 << E) - 1:
                return (INF if sign > 0 else NINF) if m == 0 else NAN
            if efield == 0:
                return sign * Fraction(m) * _p2(1 - bias - M)
            return sign * Fraction((1 << M) | m, 1 << M) * _p2(efield - bias)
        n = (code >> F) & ((1 << N) - 1)                # RING
        r = code & ((1 << F) - 1)
        if n == 0:                                      # reserved: one meaning, zero
            return Fraction(0)
    else:
        cls = (code >> 29) & 3
        if cls == 3:
            return NAN
        if cls == 1:                                    # BODY
            efield = (code >> M) & ((1 << E) - 1)
            m = code & ((1 << M) - 1)
            if efield == (1 << E) - 1:
                return INF if sign > 0 else NINF
            if efield == 0:
                return sign * Fraction(m) * _p2(1 - bias - M)
            return sign * Fraction((1 << M) | m, 1 << M) * _p2(efield - bias)
        n = (code >> F) & ((1 << N) - 1)                # RING
        r = code & ((1 << F) - 1)
        uniform = cls == 2                              # 00 hull, 10 uniform
    K = F - 1
    u = Fraction(r, 1 << F) if uniform else _hull_u(r, K, hull_s)
    return sign * (n + u)


def a21h14(code: int):
    return decode_hybrid(code, E=8, M=21, N=7, F=22, bias=127, hull_s=5, uniform=False)


def a21h14_n9(code: int):
    return decode_hybrid(code, E=10, M=19, N=9, F=20, bias=511, hull_s=5, uniform=False)


def a21h1h(code: int):
    return decode_hybrid(code, E=8, M=22, N=7, F=23, bias=127, hull_s=5, uniform=False,
                         one_class_bit=True)


def a21h1u(code: int):
    return decode_hybrid(code, E=8, M=22, N=7, F=23, bias=127, hull_s=5, uniform=True,
                         one_class_bit=True)


def p24(code: int):
    """IEEE binary32, from SPEC §4: ordinary field extraction, no project code."""
    sign = -1 if code >> 31 else 1
    efield = (code >> 23) & 0xFF
    m = code & ((1 << 23) - 1)
    if efield == 0xFF:
        return (INF if sign > 0 else NINF) if m == 0 else NAN
    if efield == 0:
        return sign * Fraction(m) * _p2(-126 - 23)
    return sign * Fraction((1 << 23) | m, 1 << 23) * _p2(efield - 127)


DECODERS = {
    "a21h14": a21h14,
    "a21h14_n9": a21h14_n9,
    "a21h1h": a21h1h,
    "a21h1u": a21h1u,
    "p24": p24,
}
