"""Exact accumulation and correctly rounded arithmetic."""
import random
from fractions import Fraction

import pytest

import modules  # noqa: F401
from core import get
from modules.compute import ExactSum, add_codes, dot_codes, dot_values, mul_codes

RNG = random.Random(7)


def _random_codes(fmt, n):
    out = []
    while len(out) < n:
        code = RNG.randrange(0, fmt.max_code + 1)
        if not isinstance(fmt.decode(code), str):
            out.append(code)
    return out


@pytest.mark.parametrize("name", ("a21h14", "p24", "q1616"))
def test_dot_is_the_exact_rational_sum(name):
    fmt = get(name)
    a, b = _random_codes(fmt, 200), _random_codes(fmt, 200)
    expected = sum((fmt.decode(x) * fmt.decode(y) for x, y in zip(a, b)), Fraction(0))
    assert dot_codes(fmt, a, b) == expected


def test_accumulation_keeps_the_tiny_terms():
    """(1 + 2**-32) - 1 is 2**-32 exactly in A21H, and 0 in binary32."""
    fmt = get("a21h14")
    tiny = Fraction(1, 1 << 32)
    big = fmt.encode(Fraction(1) + tiny)
    assert fmt.decode(big) == Fraction(1) + tiny          # representable on the hull grid
    acc = ExactSum()
    acc.add_code(fmt, big).add_code(fmt, fmt.encode("-1"))
    assert acc.value == tiny

    p24 = get("p24")
    f32 = p24.encode(Fraction(1) + tiny)                   # rounds to 1.0
    assert p24.decode(f32) == 1
    acc2 = ExactSum()
    acc2.add_code(p24, f32).add_code(p24, p24.encode("-1"))
    assert acc2.value == 0


def test_add_and_mul_are_correctly_rounded():
    fmt = get("a21h14")
    for _ in range(200):
        ca, cb = _random_codes(fmt, 2)
        exact = fmt.decode(ca) + fmt.decode(cb)
        result = add_codes(fmt, ca, cb)
        got = fmt.decode(result)
        if isinstance(got, str):
            continue
        err = abs(got - exact)
        for neighbour in (result - 1, result + 1):
            if 0 <= neighbour <= fmt.max_code:
                other = fmt.decode(neighbour)
                if not isinstance(other, str):
                    assert err <= abs(other - exact) + Fraction(0)


def test_mul_matches_the_rational_product():
    fmt = get("q1616")
    for _ in range(200):
        ca, cb = _random_codes(fmt, 2)
        exact = fmt.decode(ca) * fmt.decode(cb)
        if abs(exact) >= 32768:
            continue
        got = fmt.decode(mul_codes(fmt, ca, cb))
        assert abs(got - exact) <= Fraction(1, 1 << 17)


def test_long_accumulation_is_exact():
    fmt = get("a21h14")
    code = fmt.encode("0.001")
    value = fmt.decode(code)
    acc = ExactSum()
    for _ in range(10_000):
        acc.add_code(fmt, code)
    assert acc.value == value * 10_000


def test_dot_values_accepts_strings_and_floats():
    assert dot_values(["0.5", 2], [4, "0.25"]) == Fraction(2) + Fraction(1, 2)


def test_dot_of_different_lengths_is_refused():
    fmt = get("p24")
    with pytest.raises(ValueError):
        dot_codes(fmt, [1, 2], [1])


def test_special_values_propagate():
    fmt = get("a21h14")
    acc = ExactSum()
    acc.add_special("inf").add_special("-inf")
    assert acc.value == "nan"
    acc = ExactSum()
    acc.add_special("nan")
    assert acc.value == "nan"
    with pytest.raises(Exception):
        ExactSum().add_code(fmt, 0x3FE00000)              # +INF is not a dyadic value
