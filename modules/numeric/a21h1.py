"""BZT-A21H1 — the one-class-bit variant, built to test whether the second class bit pays.

Why it exists: A21H spends two class bits (BODY / hull ring / uniform ring / NaN) and therefore
carries a 21-bit significand. A one-bit class field gives the same payload 22 significand bits, at
the cost of one ring grid. O2 in `docs/BZT_RESEARCH_OPPORTUNITIES.md` asks which is better; this
module is the other side of that comparison, not a release format.

Layout (32 bits)

    31      sign
    30      class      0 = BODY, 1 = RING
    29..22  exponent   BODY: biased by 127; 255 with m = 0 is +-INF, with m = all ones is NaN
    21..0   payload    BODY: 22-bit significand | RING: n (7 bits) + r (23 bits)

Two grid variants share the layout:

    a21h1h  ring class uses the hull grid  (fine near integers)
    a21h1u  ring class uses the uniform grid (2**-23 everywhere in the zone)

`r = 0` in the ring class is reserved (decodes to zero, never emitted), exactly as in A21H.
Everything finite is dyadic, so `ExactSum` works without a special case.
"""
from __future__ import annotations

import math
from fractions import Fraction

from core import Format, FormatInfo, InvalidCode
from core.format import SPECIAL_INF, SPECIAL_NAN, SPECIAL_NINF, to_fraction

from .engine.a21 import AdaptiveFormat

SIGN = 1 << 31
CLASS_SHIFT = 30
BODY, RING = 0, 1
E_MAX = 255
M_BITS = 22
F_BITS = 23
BIAS = 127
SUB_SCALE = 148                       # subnormals are m * 2**-148
MAX_FINITE = Fraction((1 << 23) - 1) * (1 << 105)          # (2 - 2**-22) * 2**127
OVERFLOW_EDGE = Fraction(2) ** 128 - Fraction(2) ** 104    # max finite + half ulp
NAN_CODE = 0x3FFFFFFF
R_MASK = (1 << F_BITS) - 1
N_SHIFT = F_BITS


def _floor_log2(a: Fraction) -> int:
    n, d = a.numerator, a.denominator
    e = n.bit_length() - d.bit_length()
    while Fraction(2) ** e > a:
        e -= 1
    while Fraction(2) ** (e + 1) <= a:
        e += 1
    return e


def _rne(v: Fraction) -> int:
    q, r = divmod(v.numerator, v.denominator)
    twice = 2 * r
    if twice > v.denominator or (twice == v.denominator and q & 1):
        q += 1
    return q


class _A21H1(Format):
    grid = AdaptiveFormat("a21h1", E=8, M=M_BITS, N=7, F=F_BITS, grid="hull_flt")

    # ---- decode ---------------------------------------------------------
    def decode(self, code: int):
        if not isinstance(code, int) or not 0 <= code <= 0xFFFFFFFF:
            raise InvalidCode(f"not a 32-bit code: {code!r}")
        sign = -1 if code & SIGN else 1
        payload = code & 0x3FFFFFFF
        if (code >> CLASS_SHIFT) & 1 == BODY:
            e = payload >> M_BITS
            m = payload & ((1 << M_BITS) - 1)
            if e == E_MAX:
                if m == 0:
                    return SPECIAL_INF if sign > 0 else SPECIAL_NINF
                return SPECIAL_NAN                     # all-ones payload, and any other
            if e == 0:
                return sign * Fraction(m, 1 << M_BITS) * Fraction(2) ** (1 - BIAS)
            return sign * (1 + Fraction(m, 1 << M_BITS)) * Fraction(2) ** (e - BIAS)
        n = payload >> N_SHIFT
        r = payload & R_MASK
        if n == 0:                                     # reserved: decodes to zero
            return Fraction(0)
        return sign * (Fraction(n) + self.grid.u_of_r(r))

    # ---- encode ---------------------------------------------------------
    def encode(self, value) -> int:
        if isinstance(value, float) and not math.isfinite(value):
            if value != value:
                return NAN_CODE
            return (SIGN if value < 0 else 0) | (E_MAX << M_BITS)
        x = to_fraction(value)
        neg_zero = isinstance(value, float) and x == 0 and math.copysign(1.0, value) < 0
        if isinstance(value, str) and x == 0 and value.strip().startswith("-"):
            neg_zero = True
        sign = SIGN if (x < 0 or (x == 0 and neg_zero)) else 0
        a = abs(x)
        if a == 0:
            return sign
        if a >= OVERFLOW_EDGE:
            return sign | (E_MAX << M_BITS)

        best = (None, None)                            # (distance, code)
        body = self._encode_body(a)
        if body is not None:
            best = (abs(self.decode(body) - a), body)
        if 1 <= a < 128:
            ring = self._encode_ring(a)
            if ring is not None:
                dist = abs(self.decode(ring) - a)
                # ties prefer BODY: class rank 0 is below RING's 1 (spec §1)
                if best[0] is None or dist < best[0]:
                    best = (dist, ring)
        if best[1] is None:                            # underflow to zero
            return sign
        return sign | best[1]

    def _encode_body(self, a: Fraction) -> int | None:
        if a < Fraction(1, 1 << 126):                  # subnormal range
            m = _rne(a * (1 << SUB_SCALE))
            if m == 0:
                return None
            if m >= 1 << M_BITS:
                return 1 << M_BITS                     # smallest normal
            return m
        e = _floor_log2(a)
        m = _rne(a / Fraction(2) ** e * (1 << M_BITS))     # in [2^M, 2^(M+1)]
        if m == 1 << (M_BITS + 1):
            m = 1 << M_BITS
            e += 1
        if e > BIAS:                                   # rounded into the overflow region
            return E_MAX << M_BITS
        return ((e + BIAS) << M_BITS) | (m - (1 << M_BITS))

    def _encode_ring(self, a: Fraction) -> int | None:
        n = a.numerator // a.denominator
        if not 1 <= n <= 127:
            return None
        u = a - n
        seed = self.grid.r_of_u(u)
        best = None
        for r in (seed - 1, seed, seed + 1):
            if not 1 <= r <= R_MASK:                   # r = 0 is reserved
                continue
            value = Fraction(n) + self.grid.u_of_r(r)
            dist = abs(value - a)
            # spec §1.1 / §1: nearest, then even payload LSB (round-half-to-even). Comparing
            # only `dist` and keeping the first candidate broke that rule on exact ties (F-S6).
            key = (dist, r & 1, r)
            if best is None or key < best[0]:
                best = (key, (RING << CLASS_SHIFT) | (n << N_SHIFT) | r)
        return best[1] if best else None

    def is_canonical(self, code: int) -> bool:
        """A code is canonical when encoding its value reproduces it (layout-derived)."""
        v = self.decode(code)
        if isinstance(v, str):
            if v == "nan":
                return code == NAN_CODE
            return self.encode(float(v)) == code
        neg_zero = v == 0 and code & SIGN
        return self.encode(-0.0 if neg_zero else v) == code

    # ---- metrics --------------------------------------------------------
    def ulp(self, value):
        """Local step of the *one* grid this variant actually has."""
        x = to_fraction(value)
        a = abs(x)
        m2 = F_BITS - 1 - self.grid.hull_s
        if a == 0:
            return Fraction(2) ** -SUB_SCALE
        if 1 <= a < 128:
            if self.grid.grid == "fix":
                return Fraction(2) ** -F_BITS
            n = a.numerator // a.denominator
            d = min(a - n, 1 - (a - n))
            if d == 0:
                g_max = (1 << self.grid.hull_s) - 1
                return Fraction(2) ** -(g_max + 2) * (1 + Fraction(1, 1 << m2))
            g = -_floor_log2(d) - 2
            if g < 0:
                g = 0
            g = min(g, (1 << self.grid.hull_s) - 1)
            return Fraction(2) ** -(g + 2 + m2)
        e = _floor_log2(a)
        if e < 1 - BIAS:
            return Fraction(2) ** -SUB_SCALE
        return Fraction(2) ** (e - M_BITS)

    def to_float(self, code: int) -> float:
        v = self.decode(code)
        if v == 0 and isinstance(code, int) and code & SIGN:
            return -0.0
        return super().to_float(code)

    def capabilities(self) -> dict:
        d = super().capabilities()
        d.update({"dyadic": True, "arithmetic": True, "infinity": True, "signed_zero": True,
                  "zone": [1, 128], "significand_bits": M_BITS, "ring_bits": F_BITS})
        return d


class A21H1H(_A21H1):
    grid = AdaptiveFormat("a21h1h", E=8, M=M_BITS, N=7, F=F_BITS, grid="hull_flt")
    info = FormatInfo(
        name="a21h1h", version="0.1-ablation", bits=32, kind="adaptive",
        layout=(("sign", 31, 31), ("class", 30, 30), ("exponent", 29, 22), ("payload", 21, 0)),
        domain="+-3.4e38, absolute-error zone [1,128)",
        specials=("+0", "-0", "+inf", "-inf", "nan", "subnormal"),
        status="experimental",
        notes="one class bit + hull ring: 22-bit significand, one grid. Ablation for O2.",
    )


class A21H1U(_A21H1):
    grid = AdaptiveFormat("a21h1u", E=8, M=M_BITS, N=7, F=F_BITS, grid="fix")
    info = FormatInfo(
        name="a21h1u", version="0.1-ablation", bits=32, kind="adaptive",
        layout=(("sign", 31, 31), ("class", 30, 30), ("exponent", 29, 22), ("payload", 21, 0)),
        domain="+-3.4e38, absolute-error zone [1,128)",
        specials=("+0", "-0", "+inf", "-inf", "nan", "subnormal"),
        status="experimental",
        notes="one class bit + uniform ring: 22-bit significand, 2^-23 in the zone. Ablation for O2.",
    )


A21H1_HULL = A21H1H()
A21H1_UNIFORM = A21H1U()
