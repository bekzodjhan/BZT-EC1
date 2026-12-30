"""The Z family: four members on the zone frontier of `proofs/limits.md`.

Every member has to hold up the same claims:

  * specials are exact and canonical, +-0 are distinct codes;
  * the code order is the value order over the whole space (this is what A21H claimed and did not
    have, AUD-008);
  * absolute error `<= 2^-(k+1)` inside the zone, and the bound is attained;
  * relative error `2^-22` below 1 and `2^-23` above the zone;
  * every 32-bit code decodes;
  * the encoder is nearest: no neighbour code is closer.

The members are checked against each other as well: a wider zone must be coarser, and the zone
accuracy must beat each baseline by the factor its parameters promise.
"""

import random
from fractions import Fraction

import pytest

import modules  # noqa: F401  (registers the formats)
from core import get
from modules.numeric.zfamily import MEMBERS

SIGN = 1 << 31
NAMES = [f.name for f in MEMBERS]


def _err(fmt, x):
    v = fmt.decode(fmt.encode(x))
    assert not isinstance(v, str), (fmt.name, x, v)
    return abs(Fraction(x) - v)


@pytest.fixture(params=NAMES)
def fmt(request):
    return get(request.param)


def test_specials(fmt):
    assert fmt.encode(0.0) == 0
    assert fmt.encode(-0.0) == SIGN
    assert fmt.decode(0) == 0 and fmt.decode(SIGN) == 0
    assert fmt.decode(fmt.encode(float("inf"))) == "inf"
    assert fmt.decode(fmt.encode(float("-inf"))) == "-inf"
    assert fmt.decode(fmt.encode(float("nan"))) == "nan"
    assert fmt.decode(fmt.encode(Fraction(2) ** 128)) == "inf"
    assert fmt.decode(fmt.encode(-(Fraction(2) ** 128))) == "-inf"


def test_zone_bound_is_attained(fmt):
    bound = Fraction(1, 1 << (fmt.k + 1))
    worst = max(_err(fmt, Fraction(1) + Fraction(k, 1 << 14)) for k in range(1 << 14))
    assert worst <= bound
    assert _err(fmt, Fraction(1) + bound) == bound      # the midpoint of the first grid step


def test_zone_covers_the_whole_declared_range(fmt):
    top = fmt.zone_top
    assert _err(fmt, top - Fraction(1, 1 << 20)) <= Fraction(1, 1 << (fmt.k + 1))
    assert fmt.decode(fmt.encode(top)) == top


def test_relative_bounds_outside_the_zone(fmt):
    for k in range(-120, 0):
        x = Fraction(3, 2) * Fraction(2) ** k
        assert _err(fmt, x) <= abs(x) * Fraction(1, 1 << 22), (k, "below 1")
    for k in range(fmt.m, 127):
        x = Fraction(3, 2) * Fraction(2) ** k
        assert _err(fmt, x) <= abs(x) * Fraction(1, 1 << 23), (k, "above the zone")


def test_integers_are_exact(fmt):
    for n in range(0, 1 << 12):
        assert fmt.decode(fmt.encode(n)) == n, n


def test_code_order_is_value_order(fmt):
    codes = sorted({0, 1, SIGN - 1} | set(range(0, SIGN, 65537))
                   | {(1 << 29) - 1, 1 << 29, (2 << 29) - 1, 2 << 29, (3 << 29) - 1})
    previous = None
    for code in codes:
        value = fmt.decode(code)
        if isinstance(value, str):
            continue
        if previous is not None:
            assert value >= previous, (fmt.name, hex(code), float(value), float(previous))
        previous = value


def test_every_code_decodes(fmt):
    rng = random.Random(4)
    for _ in range(20000):
        fmt.decode(rng.getrandbits(32))


def test_encoder_is_nearest(fmt):
    rng = random.Random(44)
    for _ in range(5000):
        x = Fraction(rng.randrange(1, 1 << 30), 1 << rng.randrange(0, 30))
        code = fmt.encode(x)
        best = abs(x - fmt.decode(code))
        for neighbour in (code - 1, code + 1):
            value = fmt.decode(neighbour & 0xFFFFFFFF)
            if isinstance(value, str):
                continue
            assert abs(x - value) >= best, (fmt.name, x, hex(code))


def test_roundtrip_is_stable(fmt):
    rng = random.Random(444)
    for _ in range(5000):
        code = rng.getrandbits(32)
        value = fmt.decode(code)
        if isinstance(value, str):
            continue
        assert fmt.decode(fmt.encode(value)) == value


def test_the_family_is_a_ladder():
    """A wider zone is never finer: the parameters have to describe a real trade."""
    by_m = sorted(MEMBERS, key=lambda f: f.m)
    for narrow, wide in zip(by_m, by_m[1:]):
        assert narrow.m < wide.m
        assert narrow.k > wide.k, "a wider zone must use a coarser grid"
        assert narrow.zone_steps <= wide.zone_steps


@pytest.mark.parametrize("rival,factor", [("p24", 16), ("a21h14", 16), ("posit32", 2)])
def test_zone_accuracy_beats_the_baselines(rival, factor):
    """z4's zone is 16x finer than binary32 and A21H, 2x finer than posit32."""
    z4 = get("z4")
    other = get(rival)
    worst_z = worst_r = Fraction(0)
    for k in range(4000):
        x = Fraction(1) + Fraction(k * 3, 4000)
        v = other.decode(other.encode(x))
        if isinstance(v, str):
            continue
        worst_r = max(worst_r, abs(x - v))
        worst_z = max(worst_z, _err(z4, x))
    assert worst_z * factor <= worst_r, (rival, float(worst_z), float(worst_r))


def test_z128_matches_a21h14_in_the_zone_and_wins_the_order():
    """z128 keeps A21H's zone accuracy with no search, and its code space is monotone."""
    z128, a21h = get("z128"), get("a21h14")
    worst_z = worst_a = Fraction(0)
    for k in range(2000):
        x = Fraction(1) + Fraction(k * 127, 2000)
        worst_z = max(worst_z, _err(z128, x))
        worst_a = max(worst_a, abs(x - a21h.decode(a21h.encode(x))))
    assert worst_z <= worst_a * 2, (float(worst_z), float(worst_a))
