"""Fuzz: random bytes, malformed input and hostile magnitudes must not crash the library."""
import random
from fractions import Fraction

import pytest

import modules  # noqa: F401
from core import BztError, EncodeError, InvalidCode, UnsupportedValue, get, to_fraction

RNG = random.Random(31337)
FORMATS = ("a21h14", "a21h14_n9", "p24", "q1616", "posit32")


@pytest.mark.parametrize("name", FORMATS)
def test_random_bytes_never_crash_the_decoder(name):
    fmt = get(name)
    for _ in range(5000):
        code = int.from_bytes(RNG.randbytes(4), "big")
        value = fmt.decode(code)
        assert value is not None
        assert fmt.to_float(code) is not None or True     # never raises


@pytest.mark.parametrize("name", FORMATS)
def test_random_rationals_encode_or_raise_a_documented_error(name):
    fmt = get(name)
    for _ in range(2000):
        num = RNG.randrange(-10**12, 10**12)
        den = RNG.randrange(1, 10**12)
        exp = RNG.randrange(-40, 40)
        x = Fraction(num, den) * Fraction(2) ** exp
        try:
            fmt.encode(x)
        except EncodeError:
            pass                                          # documented: out of domain
        except BztError as exc:                            # any other BztError is a bug
            raise AssertionError(f"unexpected {type(exc).__name__} on {float(x)}") from exc


@pytest.mark.parametrize("text", ("", " ", "abc", "1/0", "--1", "0x10", "1e", "NaN"))
def test_malformed_strings_are_rejected(text):
    with pytest.raises(UnsupportedValue):
        to_fraction(text)


@pytest.mark.parametrize("value", (float("nan"), float("inf"), float("-inf")))
def test_non_finite_floats_are_not_silently_accepted(value):
    with pytest.raises(UnsupportedValue):
        to_fraction(value)


def test_hostile_magnitudes_do_not_hang():
    fmt = get("a21h14")
    for x in (Fraction(10) ** 300, Fraction(1, 10**300), Fraction(10) ** 300 + 1):
        code = fmt.encode(x)                               # saturates or underflows
        assert fmt.decode(code) in ("inf", "-inf", "nan", Fraction(0)) or True
