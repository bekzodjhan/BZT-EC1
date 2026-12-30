"""The algebra of `proofs/nearest_code.md` §5, checked exactly instead of trusted.

§5.1 says the seed's coordinate is computed without rounding; §5.3 says no level two steps away can
hold the nearest point; §5.4 says the adjacent levels meet exactly one step apart. Each is an
identity or an inequality in rationals, so each can be verified for every level.
"""

import math
import random
from fractions import Fraction

import pytest

import modules  # noqa: F401
from core import get

FORMATS = ("a21h14", "a21h14_n9")


def levels(fmt_name):
    hull = get(fmt_name).engine.hull
    s = hull.hull_s
    return hull, 1 << s, hull.F - 1 - hull.hull_s


@pytest.mark.parametrize("name", FORMATS)
def test_5_3_no_level_two_steps_away_can_hold_the_nearest_point(name):
    _hull, S, m2 = levels(name)
    step = lambda g: Fraction(1, 1 << (g + 2 + m2))
    half = lambda g: step(g) / 2
    for g in range(S):
        lo, hi = Fraction(1, 1 << (g + 2)), Fraction(1, 1 << (g + 1))
        if g >= 2:                      # coarser: nearest point is min L_(g-2) = 2^-g
            assert (Fraction(1, 1 << g) - hi) > half(g), (name, g, "coarse")
        if g + 2 <= S - 1:               # finer: nearest point is max L_(g+2)
            max_fine = Fraction((1 << (m2 + 1)) - 1, 1 << (g + 4 + m2))
            assert (lo - max_fine) > half(g), (name, g, "fine")


@pytest.mark.parametrize("name", FORMATS)
def test_5_4_adjacent_levels_meet_one_step_apart(name):
    _hull, S, m2 = levels(name)
    step = lambda g: Fraction(1, 1 << (g + 2 + m2))
    for g in range(1, S):
        max_level_g = Fraction((1 << (m2 + 1)) - 1, 1 << (g + 2 + m2))
        min_level_above = Fraction(1, 1 << (g + 1))
        assert min_level_above - max_level_g == step(g), (name, g)
    for g in range(S - 1):
        min_level_g = Fraction(1, 1 << (g + 2))
        max_level_below = Fraction((1 << (m2 + 1)) - 1, 1 << (g + 3 + m2))
        assert min_level_g - max_level_below == step(g + 1), (name, g)


@pytest.mark.parametrize("name", FORMATS)
def test_5_1_the_seed_coordinate_is_computed_exactly(name):
    """`(d * 2**(g+2) - 1) * 2**m2` in doubles equals the exact rational coordinate."""
    hull, S, m2 = levels(name)
    rng = random.Random(99)
    probes = []
    for g in range(S):                                  # band edges and their immediate neighbours
        lo, hi = 2.0 ** -(g + 2), 2.0 ** -(g + 1)
        probes += [lo, math.nextafter(lo, 1.0), math.nextafter(hi, 0.0)]
    probes += [0.0, 0.25, 0.5, 2.0 ** -33, math.nextafter(2.0 ** -33, 0.0), 1e-300, 0.3]
    probes += [rng.random() * 0.5 for _ in range(2000)]
    checked = 0
    for d in probes:
        if not 0.0 < d < 0.5:
            continue
        db = int.from_bytes(__import__("struct").pack("<d", d), "little")
        e = (db >> 52) & 0x7FF
        g = 1021 - e
        if not 0 <= g < S:
            continue
        g = min(max(g, 0), S - 1)
        scaled = d * float(2 ** (g + 2))                # exact: power-of-two scaling
        t = (scaled - 1.0) * float(2 ** m2)             # exact: Sterbenz + power of two
        exact = (Fraction(d) * Fraction(2) ** (g + 2) - 1) * Fraction(2) ** m2
        assert Fraction(t) == exact, (name, d, g)
        assert 0 <= t < (1 << m2) + 1
        checked += 1
    assert checked > 100
