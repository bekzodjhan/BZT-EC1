"""BZT-CE32 v1.4 — one meaning per 32-bit code.

The v1.3 hybrid overloaded class `10`: it was the uniform ring for every payload except
payload zero, which was ±INF. v1.4 removes the exception. Class `10` is the uniform grid and
nothing else; ±INF moves to the code BODY already reserved for it (`E = 0xFF`).

    class 00  RING_HULL    s | 00 | n(7) | r(22)      n in [1, 127] canonical
    class 01  BODY         s | 01 | E(8) | m(21)      E = 0xFF -> +-INF (m = 0 canonical)
    class 10  RING_UNIFORM s | 10 | n(7) | r(22)      every payload legal
    class 11  NaN          s | 11 | payload           canonical 0x7FFFFFFF

Two views of the same 32-bit word, both used here:

* `decode` is total: every one of the 2^32 codes has exactly one meaning.
* `encode` emits canonical codes only: the lowest class rank that attains the smallest exact
  error (RING_HULL < BODY < RING_UNIFORM < NaN), with ties inside a class broken by the payload
  LSB so that rounding is round-half-to-even (the same rule BODY uses via `rne_scaled`). Duplicate codes (a ring value that both grids
  represent, BODY inside the zone, `n = 0` ring codes) are legal to decode and never emitted.

`sort_key` is the *value* order over the whole code space; `order_key` is only the order
inside one class. They are deliberately different functions (audit F-A2).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from fractions import Fraction

from .a21 import (A21, A21_FIX, A21_N9, A21_FIX_N9, BODY, CLASS_SHIFT, NAN, RING, SIGN,
                  _frac)
from .reference import pow2

# canonical specials: the sign is or-ed in, so these are the sign-less payloads
CANON_INF = (BODY << CLASS_SHIFT) | (0xFF << 21)      # 0x3FE00000, valid only for E = 8, M = 21
CANON_NAN = 0x7FFFFFFF
RING_UNIFORM = 2

# every value in the format is an integer multiple of 2**-K_SCALE (see `dyadic`)
K_SCALE = 148


@dataclass(frozen=True)
class V14Format:
    """A v1.4 hybrid: hull grid in class 00, uniform grid in class 10, INF in BODY."""

    name: str = "a21h14"
    hull: object = A21
    uniform: object = A21_FIX

    def __post_init__(self):
        h, u = self.hull, self.uniform
        if (h.E, h.M, h.N, h.F, h.hull_s) != (u.E, u.M, u.N, u.F, h.hull_s):
            raise ValueError("v1.4 parents must share the payload split")

    # ---- geometry ----------------------------------------------------------
    @property
    def E(self):
        return self.hull.E

    @property
    def M(self):
        return self.hull.M

    @property
    def N(self):
        return self.hull.N

    @property
    def F(self):
        return self.hull.F

    @property
    def zone(self):
        return self.hull.zone

    @property
    def hull_s(self):
        return self.hull.hull_s

    @property
    def bias(self):
        return self.hull.bias

    @property
    def canon_inf(self) -> int:
        """Canonical infinity *for this layout*: BODY with the top exponent and a zero payload.

        The module constant `CANON_INF` hardcodes E = 8, M = 21, which is wrong for any variant
        that changes the exponent or significand width (F-S5: `a21h14_n9` encoded infinity as
        `0x3FE00000`, i.e. 2^512, and overflow silently produced a finite number).
        """
        return (BODY << CLASS_SHIFT) | (((1 << self.E) - 1) << self.M)

    @property
    def e_max(self):
        return self.hull.e_max

    @property
    def bits(self):
        return 32

    # ---- encode ------------------------------------------------------------
    def _candidates(self, a: Fraction):
        cands = []
        body = self.hull._body(a)
        if body is not None and body[1] != 0:
            cands.append(((BODY << CLASS_SHIFT) | body[0], body[1]))
        if 1 <= a < self.zone:
            for payload, value in self.hull._ring_candidates(a):
                cands.append(((RING << CLASS_SHIFT) | payload, value))
            for payload, value in self.uniform._ring_candidates(a):
                cands.append(((RING_UNIFORM << CLASS_SHIFT) | payload, value))
        return cands

    def encode_frac(self, x, negative_zero: bool = False) -> int:
        if isinstance(x, float) and not math.isfinite(x):
            return CANON_NAN if x != x else ((SIGN if x < 0 else 0) | self.canon_inf)
        if isinstance(x, float) and x == 0.0:
            negative_zero = negative_zero or math.copysign(1.0, x) < 0
        if isinstance(x, str) and x.strip().startswith("-"):
            negative_zero = negative_zero or _frac(x) == 0
        a0 = _frac(x)
        sign = SIGN if (a0 < 0 or (a0 == 0 and negative_zero)) else 0
        a = abs(a0)
        if a == 0:
            return sign | (BODY << CLASS_SHIFT)          # canonical +-0
        if self.hull._body(a) is None:                   # overflow
            return sign | self.canon_inf
        cands = self._candidates(a)
        if not cands:                                    # underflow: BODY rounded to zero
            return sign | (BODY << CLASS_SHIFT)
        # nearest, then lowest class rank, then even payload LSB (round-half-to-even on a tie)
        best = min(cands, key=lambda cv: (abs(cv[1] - a), (cv[0] >> CLASS_SHIFT) & 3,
                                         cv[0] & 1, cv[0]))
        return sign | best[0]

    encode = encode_frac

    # ---- decode ------------------------------------------------------------
    def decode_frac(self, code: int):
        code &= 0xFFFFFFFF
        sign = -1 if code & SIGN else 1
        cls = (code >> CLASS_SHIFT) & 3
        payload = code & ((1 << CLASS_SHIFT) - 1)
        if cls == NAN:
            return math.nan
        if cls == BODY:                                  # E = 0xFF decodes to +-INF inside
            return sign * self.hull.decode_frac(payload | (BODY << CLASS_SHIFT))
        grid = self.hull if cls == RING else self.uniform
        n = payload >> self.F
        r = payload & ((1 << self.F) - 1)
        return sign * (n + grid.u_of_r(r))

    decode = decode_frac

    def decode_f64(self, code: int) -> float:
        v = self.decode_frac(code)
        if isinstance(v, Fraction) and v == 0:
            return -0.0 if code & SIGN else 0.0
        return float(v)

    # ---- vector helpers ----------------------------------------------------
    def quantize(self, x):
        import numpy as np
        arr = np.asarray(x, dtype=np.float64)
        flat = arr.ravel()
        out = np.array([self.decode_f64(self.encode_frac(float(v))) for v in flat],
                       dtype=np.float64)
        return out.reshape(arr.shape) if arr.ndim else out[0]

    def roundtrip(self, x):
        return self.decode_frac(self.encode_frac(x))

    def is_canonical(self, code: int) -> bool:
        v = self.decode_frac(code)
        if isinstance(v, float):
            return code == (CANON_NAN if v != v else ((SIGN if v < 0 else 0) | self.canon_inf))
        return self.encode_frac(v, negative_zero=bool(code & SIGN)) == code & 0xFFFFFFFF

    # ---- exact dyadic form -------------------------------------------------
    def dyadic(self, code: int):
        """(sign, p, k) with value = sign * p / 2**k, exactly. Specials return None."""
        code &= 0xFFFFFFFF
        cls = (code >> CLASS_SHIFT) & 3
        payload = code & ((1 << CLASS_SHIFT) - 1)
        if cls == NAN:
            return None
        sign = -1 if code & SIGN else 1
        if cls == BODY:
            efield = payload >> self.M
            m = payload & ((1 << self.M) - 1)
            if efield == self.hull.e_max:
                return None                                   # +-INF
            if efield == 0:
                return (sign, m, self.M + self.hull.bias - 1)
            p = (1 << self.M) | m
            k = self.hull.bias + self.M - efield
            if k < 0:                                         # integer value
                return (sign, p << -k, 0)
            return (sign, p, k)
        grid = self.hull if cls == RING else self.uniform
        n = payload >> self.F
        r = payload & ((1 << self.F) - 1)
        u = grid.u_of_r(r)
        k = u.denominator.bit_length() - 1                    # u is dyadic
        return (sign, n * (1 << k) + u.numerator, k)


A21H14 = V14Format()
A21H14_N9 = V14Format("a21h14_n9", A21_N9, A21_FIX_N9)
V14_FORMATS = {f.name: f for f in (A21H14, A21H14_N9)}

# ---- ordering -------------------------------------------------------------
# bucket order: -INF < negative finite < -0 < +0 < positive finite < +INF < NaN
_NEG_INF, _NEG, _NEG_ZERO, _POS_ZERO, _POS, _POS_INF, _NAN = range(7)


def sort_key(code: int, fmt: V14Format = A21H14):
    """Exact total-order key over all 2^32 codes; independent of binary64.

    Returns `(bucket, value)` where the integer `value` is the exact magnitude scaled by
    2**K_SCALE (negated for the negative half). Every finite value of the format is a multiple
    of 2**-K_SCALE, so the scaling is exact; the largest magnitude is below 2**128, so the
    integer never exceeds 2**276.

    Order: -INF < negative finite (ascending) < -0 < +0 < positive finite < +INF < NaN.
    Both zeros are distinct and -0 sorts first; NaN sorts last and is a single bucket, so the
    key is a deterministic total order (NaN payloads are not preserved by the format).
    """
    code &= 0xFFFFFFFF
    cls = (code >> CLASS_SHIFT) & 3
    if cls == NAN:
        return (_NAN, 0)
    d = fmt.dyadic(code)
    if d is None:                                             # +-INF
        return (_NEG_INF, 0) if code & SIGN else (_POS_INF, 0)
    sign, p, k = d
    assert k <= K_SCALE, f"dyadic exponent {k} exceeds K_SCALE"
    mag = p << (K_SCALE - k)
    if p == 0:
        return (_NEG_ZERO, 0) if sign < 0 else (_POS_ZERO, 0)
    return (_NEG, -mag) if sign < 0 else (_POS, mag)


def order_key(code: int) -> int:
    """Within-class order only (audit F-A2).

    Inside one class, ascending codes give ascending values for the positive half and
    descending values for the negative half, so this signed transform sorts a class exactly.
    It is **not** a value order across classes — use `sort_key` for that.
    """
    code &= 0xFFFFFFFF
    return (code ^ 0x80000000) if code < 0x80000000 else (~code & 0xFFFFFFFF)
