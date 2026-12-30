"""Does `encode` really return the nearest code? (finding F-A20, hypothesis H3)

The encoder is a *seeded* search: `r_of_u` proposes a ring code and `_ring_candidates` looks at
`r0 - 2 .. r0 + 2` in the neighbouring integer cells, then takes the nearest among those and the
BODY candidate. That is fast and empirically right, but "empirically" is not "proved", and the
ledger says so. This test brute-forces instead:

* for each integer part `n-1, n, n+1`, binary-search the *exact monotone* ring map for the nearest
  `r` (independent of `r_of_u`), on both grids;
* add the BODY code for the value's binade;
* the true minimum distance is the best of those, and the encoder must match it.

A failure here is a counterexample with a code, the value, both distances and the winner.
"""
from __future__ import annotations

import random
from fractions import Fraction

import pytest

import modules  # noqa: F401
from core import get
from core.format import to_fraction

P = lambda k: Fraction(2) ** k  # noqa: E731
SAMPLES = 1500
FORMATS = ("a21h14", "a21h14_n9", "a21h1h", "a21h1u")


RING_BITS = {"a21h14": 22, "a21h14_n9": 20, "a21h1h": 23, "a21h1u": 23}
ZONE = {"a21h14": 128, "a21h14_n9": 512, "a21h1h": 128, "a21h1u": 128}


def _ring_code(fmt, grid: int, n: int, r: int) -> int:
    """Build a ring code by hand: `grid` 0 = hull, 1 = uniform."""
    shift = RING_BITS[fmt.name]
    if fmt.name.startswith("a21h1"):
        return (1 << 30) | (n << shift) | r
    return ((0 if grid == 0 else 2) << 29) | (n << shift) | r


def _best_ring(fmt, grid: int, n: int, x: Fraction):
    """Nearest ring value in cell `n` on one grid, by bisection on the exact monotone map."""
    R = 1 << RING_BITS[fmt.name]
    lo, hi = 0, R - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if fmt.decode(_ring_code(fmt, grid, n, mid)) < x:
            lo = mid + 1
        else:
            hi = mid
    best = None
    for r in {max(0, lo - 1), lo, min(R - 1, lo + 1)}:
        code = _ring_code(fmt, grid, n, r)
        v = fmt.decode(code)
        if isinstance(v, str):
            continue
        d = abs(to_fraction(v) - x)
        if best is None or d < best[0]:
            best = (d, code, v)
    return best


def _is_body(fmt, code: int) -> bool:
    if fmt.name.startswith("a21h1"):
        return not ((code >> 30) & 1)
    return ((code >> 29) & 3) == 1


def nearest_by_brute_force(fmt, x: Fraction):
    n, zone = int(x), ZONE[fmt.name]
    best = None
    for dn in (-1, 0, 1):
        cell = n + dn
        if not 1 <= cell < zone:
            continue
        for grid in (0, 1):
            cand = _best_ring(fmt, grid, cell, x)
            if cand and (best is None or cand[0] < best[0]):
                best = cand
    body = fmt.encode(x)
    if _is_body(fmt, body):
        v = fmt.decode(body)
        if not isinstance(v, str):
            d = abs(to_fraction(v) - x)
            if best is None or d <= best[0]:
                best = (d, body, v)
    return best


def _samples(fmt, count: int):
    rng = random.Random("nearest-" + fmt.name)
    zone = ZONE[fmt.name]
    for _ in range(count):
        kind = rng.randrange(4)
        if kind == 0:                       # anywhere in the zone
            x = Fraction(rng.randrange(1, zone - 1)) + Fraction(rng.getrandbits(30),
                                                              1 << rng.randrange(1, 60))
        elif kind == 1:                     # just above an integer
            x = Fraction(rng.randrange(1, zone - 1)) + P(-rng.randrange(20, 52))
        elif kind == 2:                     # just below an integer
            x = Fraction(rng.randrange(2, zone)) - P(-rng.randrange(20, 52))
        else:                               # near the middle of a cell
            x = Fraction(rng.randrange(1, zone - 1), 2) + Fraction(rng.getrandbits(20),
                                                                 1 << rng.randrange(20, 50))
        x = x if x < zone else Fraction(zone) - P(-40)
        yield x


@pytest.mark.parametrize("name", FORMATS)
def test_encode_is_nearest(name):
    fmt = get(name)
    failures = []
    for x in _samples(fmt, SAMPLES):
        if not 1 <= x < ZONE[name]:
            continue
        code = fmt.encode(x)
        got = abs(to_fraction(fmt.decode(code)) - x)
        want = nearest_by_brute_force(fmt, x)
        if want is None:
            continue
        if got > want[0]:
            failures.append({
                "value": str(x), "encoded": hex(code), "error": float(got),
                "nearest": hex(want[1]), "nearest_error": float(want[0]),
                "ratio": float(got / want[0]) if want[0] else float("inf"),
            })
    assert not failures, (f"{len(failures)} counterexamples, worst: "
                          f"{max(failures, key=lambda f: f['ratio'])}")
