"""Does the +-1 window choose exactly what the +-2 window chose?

`benchmarks/ring_window.py` proves the true nearest ring code is within one of the seed over the
whole fraction space, so a +-1 window contains it. This script checks the *other* half of the
question: that shrinking the window changes no code, including the tie-break, on a large sample of
awkward values (random bit patterns, hull-grid midpoints, and the clamped deepest band).
"""
from __future__ import annotations

import random
import sys
from fractions import Fraction

sys.path.insert(0, ".")
import modules  # noqa: F401
from core import get

F = get("a21h14").engine
HULL, UNIF, BODY = F.hull, F.uniform, 1
CLASS_SHIFT = 29


def window_candidates(fmt, a: Fraction, radius: int):
    n = a.numerator // a.denominator
    u = a - n
    r0 = fmt.r_of_u(u)
    top = 1 << fmt.F
    out = []
    for dr in range(-radius, radius + 1):
        for dn in (0, 1):
            nn, rr = n + dn, r0 + dr
            while rr < 0:
                rr += top
                nn -= 1
            while rr >= top:
                rr -= top
                nn += 1
            if 1 <= nn < fmt.zone:
                out.append(((nn << fmt.F) | rr, nn + fmt.u_of_r(rr)))
    return out


def choose(cands, a):
    return min(cands, key=lambda cv: (abs(cv[1] - a), (cv[0] >> CLASS_SHIFT) & 3, cv[0] & 1, cv[0]))[0]


def old_choice(a: Fraction) -> int:
    body = HULL._body(a)
    cands = []
    if body is not None and body[1] != 0:
        cands.append(((BODY << CLASS_SHIFT) | body[0], body[1]))
    if 1 <= a < F.zone:
        cands += [((0 << CLASS_SHIFT) | p, v) for p, v in window_candidates(HULL, a, 2)]
        cands += [((2 << CLASS_SHIFT) | p, v) for p, v in window_candidates(UNIF, a, 2)]
    return choose(cands, a) if cands else (BODY << CLASS_SHIFT)


def new_choice(a: Fraction) -> int:
    cands = F._candidates(a)
    return choose(cands, a) if cands else (BODY << CLASS_SHIFT)


def awkward_values(rng: random.Random, count: int):
    """Random bit patterns, hull midpoints, uniform midpoints, and the deepest gap band."""
    seen = set()
    out = []
    while len(out) < count:
        kind = rng.randrange(4)
        if kind == 0:
            x = Fraction(rng.getrandbits(53), 1 << 52) * rng.randrange(1, 128)
        elif kind == 1:
            r = rng.randrange(1, 1 << HULL.F)
            x = Fraction(63) + (HULL.u_of_r(r) + HULL.u_of_r(r + 1)) / 2
        elif kind == 2:
            r = rng.randrange(0, 1 << UNIF.F)
            x = Fraction(63) + (Fraction(r, 1 << UNIF.F) + Fraction(r + 1, 1 << UNIF.F)) / 2
        else:
            k = rng.randrange(1, 1 << (HULL.hull_s + 4))
            x = Fraction(63) + Fraction(1, k)
        x = abs(x)
        a = x if x >= 1 else Fraction(1)
        if a in seen or not (1 <= a < F.zone):
            continue
        seen.add(a)
        out.append(a)
    return out


def main(count: int = 40_000) -> int:
    rng = random.Random(20261231)
    values = awkward_values(rng, count)
    bad = 0
    for a in values:
        o, n = old_choice(a), new_choice(a)
        if o != n:
            bad += 1
            if bad <= 5:
                print(f"MISMATCH a={float(a)!r} old={o:#010x} new={n:#010x}")
    print(f"checked {len(values)} values, {bad} mismatches")
    return bad


if __name__ == "__main__":
    raise SystemExit(1 if main(int(sys.argv[1]) if len(sys.argv) > 1 else 40_000) else 0)
