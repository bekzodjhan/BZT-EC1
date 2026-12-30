"""An encoder written from `docs/FORMAT_SPEC.md`, sharing no code with the engine.

The independent decoder (`independent.py`) answers "what does this code mean". This module answers
the harder question: "which code should this value get". Canonicality, the BODY-vs-ring choice and
the tie-break are exactly the places where a spec is usually under-determined and where an
implementation silently disagrees with its own document, so they are checked from a second
implementation rather than argued about.

Method. Only `fmt.decode` is trusted, plus exact `Fraction` arithmetic:

* BODY: `floor(log2)` for the exponent, `round-half-even` for the significand, carried into the next
  binade when the rounding overflows the field.
* ring: the fraction index is found by **bisection on the exact monotone decode**, per grid
  (hull, uniform) and per cell (`n`, `n + 1`) — no seed, no window, no `r_of_u`.
* choice: nearest value, then lowest class rank, then even payload LSB (spec §1, "Tie-break").

The result is slow (≈ 10^2 decodes per value) and that is fine: it is the oracle, not the format.
"""
from __future__ import annotations

from fractions import Fraction

from core.format import to_fraction

SIGN = 1 << 31

# name -> (exponent bits, significand bits, ring integer bits, ring fraction bits, bias,
#          zone width, hull bits, class bits, BODY class id, NaN class id, uniform class id)
LAYOUT = {
    "a21h14":    (8, 21, 7, 22, 127, 128, 5, 2, 1, 3, 2),
    "a21h14_n9": (10, 19, 9, 20, 511, 512, 5, 2, 1, 3, 2),
    "a21h1h":    (8, 22, 7, 23, 127, 128, 5, 1, 0, 0, 1),
    "a21h1u":    (8, 22, 7, 23, 127, 128, 5, 1, 0, 0, 1),
}


def _floor_log2(a: Fraction) -> int:
    e = a.numerator.bit_length() - a.denominator.bit_length()
    while Fraction(2) ** e > a:
        e -= 1
    while Fraction(2) ** (e + 1) <= a:
        e += 1
    return e


def _round_half_even(x: Fraction) -> int:
    """Nearest integer; an exact half goes to the even neighbour."""
    floor = x.numerator // x.denominator
    frac = x - floor
    if frac < Fraction(1, 2):
        return floor
    if frac > Fraction(1, 2):
        return floor + 1
    return floor if floor % 2 == 0 else floor + 1


class IndependentEncoder:
    def __init__(self, fmt):
        if fmt.name not in LAYOUT:
            raise ValueError(f"no independent encoder for {fmt.name!r}")
        (self.E, self.M, self.N, self.F, self.bias, self.zone, self.hull_s,
         self.class_bits, self.body_class, self.nan_class, self.uniform_class) = LAYOUT[fmt.name]
        self.fmt = fmt
        self.sign_bit = 31
        self.class_shift = 31 - self.class_bits     # sign is bit 31, class sits below it
        self.payload_bits = self.class_shift
        self.grids = (0, 1) if self.class_bits == 2 else (0,)   # one-class-bit: one grid

    # ---- BODY -----------------------------------------------------------------------------
    def body_code(self, a: Fraction) -> tuple[int, Fraction] | None:
        """(`payload`, value) for the BODY class, or None on overflow."""
        e_max = (1 << self.E) - 1
        if a == 0:
            return 0, Fraction(0)
        e = _floor_log2(a)
        if e < 1 - self.bias:                                   # subnormal
            m = _round_half_even(a / Fraction(2) ** (1 - self.bias - self.M))
            if m == 0:
                return 0, Fraction(0)
            if m >= 1 << self.M:
                return (1 << self.M), Fraction(2) ** (1 - self.bias)
            return m, m * Fraction(2) ** (1 - self.bias - self.M)
        E = e + self.bias
        if E >= e_max - 1:
            return None                                         # overflow -> infinity
        m = _round_half_even((a / Fraction(2) ** e - 1) * (1 << self.M))
        if m == 1 << self.M:
            m, E = 0, E + 1
            if E >= e_max - 1:
                return None
        value = Fraction(2) ** (E - self.bias) * (1 + Fraction(m, 1 << self.M))
        return (E << self.M) | m, value

    # ---- ring -----------------------------------------------------------------------------
    def ring_best(self, grid: int, n: int, x: Fraction):
        """Nearest ring code in cell `n` on one grid, by bisection on the exact decode."""
        shift = self.F
        if self.class_bits == 2:
            cls = 0 if grid == 0 else self.uniform_class
            base = cls << self.class_shift
        else:
            base = 1 << self.class_shift
            if grid == 1:
                return None                                     # one-class-bit: RING is one grid
        lo, hi = 0, (1 << shift) - 1
        while lo < hi:
            mid = (lo + hi) // 2
            if self.fmt.decode(base | (n << shift) | mid) < x:
                lo = mid + 1
            else:
                hi = mid
        best = None
        for r in sorted({max(0, lo - 1), lo, min((1 << shift) - 1, lo + 1)}):
            code = base | (n << shift) | r
            v = self.fmt.decode(code)
            if isinstance(v, str):
                continue
            cls = (code >> self.class_shift) & ((1 << self.class_bits) - 1)
            key = (abs(to_fraction(v) - x), cls, code & 1, code)
            if best is None or key < best[0]:
                best = (key, code, to_fraction(v))
        return None if best is None else (best[0][0], best[1], best[2])

    # ---- the encoder ----------------------------------------------------------------------
    def encode(self, value) -> int:
        if isinstance(value, str):
            neg = value.strip().startswith("-") and to_fraction(value) == 0
            x = Fraction(0) if neg else to_fraction(value)
        else:
            x = to_fraction(value)
            neg = False
        if x == 0 and not neg:
            return self.body_class << self.class_shift                 # +0
        sign = SIGN if (x < 0 or neg) else 0
        a = abs(x)
        candidates = []

        body = self.body_code(a)
        if body is not None:
            candidates.append((abs(body[1] - a), self.body_class, body[0] & 1,
                               (self.body_class << self.class_shift) | body[0]))
        elif a != 0:
            return sign | self._inf_code()                              # overflow

        if 1 <= a < self.zone:
            n = a.numerator // a.denominator
            for grid in self.grids:
                for cell in (n, n + 1):
                    if not 1 <= cell < self.zone:
                        continue
                    cand = self.ring_best(grid, cell, a)
                    if cand is None:
                        continue
                    cls = (cand[1] >> self.class_shift) & ((1 << self.class_bits) - 1)
                    candidates.append((cand[0], cls, cand[1] & 1, cand[1]))

        if not candidates:
            return sign | (self.body_class << self.class_shift)          # underflow -> +-0
        best = min(candidates, key=lambda c: (c[0], c[1], c[2], c[3]))
        return sign | best[3]

    def _inf_code(self) -> int:
        return (self.body_class << self.class_shift) | (((1 << self.E) - 1) << self.M)


def encoder_for(fmt) -> IndependentEncoder:
    return IndependentEncoder(fmt)
