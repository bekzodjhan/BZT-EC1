"""Round-trip: exact for representable values, inside a bound for everything else."""
import random
from fractions import Fraction

import pytest

import modules  # noqa: F401
from benchmarks import datasets
from core import get

FORMATS = ("a21h14", "a21h14_n9", "p24", "q1616", "posit32")
RNG = random.Random(4242)


def _random_codes(fmt, n=1500):
    for _ in range(n):
        yield RNG.randrange(0, fmt.max_code + 1)


@pytest.mark.parametrize("name", FORMATS)
def test_reencoding_a_decoded_value_preserves_it(name):
    """encode(decode(c)) must not move the value, except for redundant codes.

    A21H has 0.4 % ring codes with n = 0 (values in (0,1)) that BODY represents at least as
    well; the encoder always prefers BODY there, so the value may move by at most one
    BODY ulp. Everywhere else the round-trip is exact. See docs/KNOWN_ISSUES.md (F-EC1-01).
    """
    fmt = get(name)
    exact = moved = 0
    for code in _random_codes(fmt):
        value = fmt.decode(code)
        if isinstance(value, str):
            continue
        again = fmt.decode(fmt.encode(value))
        if again == value:
            exact += 1
            continue
        moved += 1
        if name.startswith("a21h"):
            assert ((code >> 29) & 3) in (0, 2)          # ring code
            assert (code & ((1 << 29) - 1)) >> 22 == 0   # n = 0
            assert abs(again - value) <= abs(value) * Fraction(1, 1 << 22)
        else:
            raise AssertionError((name, hex(code), value, again))
    assert exact > 1000
    assert moved <= len(range(0, 1)) or moved < 20


@pytest.mark.parametrize("name", FORMATS)
def test_encoding_is_idempotent_on_the_code(name):
    fmt = get(name)
    for _ in range(500):
        code = RNG.randrange(0, fmt.max_code + 1)
        value = fmt.decode(code)
        if isinstance(value, str):
            continue
        once = fmt.encode(value)
        twice = fmt.encode(fmt.decode(once))
        assert fmt.encode(fmt.decode(twice)) == twice      # stable after one step


def test_p24_relative_error_is_at_most_half_an_ulp():
    fmt = get("p24")
    for x in datasets.uniform_pm1(300) + datasets.uniform_pm128(300):
        if x == 0:
            continue
        err = abs(fmt.decode(fmt.encode(x)) - x)
        assert err <= abs(x) * Fraction(1, 1 << 23), x


def test_a21h_absolute_error_inside_the_zone():
    fmt = get("a21h14")
    bound = Fraction(1, 1 << 22)          # 2**-22 = half the uniform ring step
    for x in datasets.market_cents(300) + datasets.near_integer(300):
        if not 1 <= abs(x) < 128:
            continue
        err = abs(fmt.decode(fmt.encode(x)) - x)
        assert err <= bound, (float(x), float(err))


def test_a21h_relative_error_outside_the_zone():
    fmt = get("a21h14")
    for x in datasets.uniform_pm1(200):
        if x == 0 or not 0.25 <= abs(x) < 1:
            continue
        err = abs(fmt.decode(fmt.encode(x)) - x)
        assert err <= abs(x) * Fraction(1, 1 << 20), (float(x), float(err))


def test_q1616_step_is_exact():
    fmt = get("q1616")
    step = Fraction(1, 1 << 16)
    for x in datasets.market_cents(300):
        if not -32768 <= x < 32768:
            continue
        err = abs(fmt.decode(fmt.encode(x)) - x)
        assert err <= step / 2, (float(x), float(err))


def test_posit32_relative_error_is_small_away_from_the_extremes():
    fmt = get("posit32")
    for x in datasets.uniform_pm1(200) + datasets.uniform_pm128(200):
        if not 1e-3 <= abs(x) <= 1e3:
            continue
        err = abs(fmt.decode(fmt.encode(x)) - x)
        assert err <= abs(x) * Fraction(1, 1 << 20), (float(x), float(err))
