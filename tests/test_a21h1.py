"""The one-class-bit ablation format: correct rounding, specials, and exact accumulation."""
import random
from fractions import Fraction

import pytest

import modules  # noqa: F401
from benchmarks import datasets
from modules.compute.exact import ExactSum
from core import get

VARIANTS = ("a21h1h", "a21h1u")
RNG = random.Random(11)


@pytest.mark.parametrize("name", VARIANTS)
def test_every_sampled_value_is_correctly_rounded(name):
    fmt = get(name)
    for x in datasets.market_cents(300) + datasets.near_integer(300) + datasets.adversarial(120):
        back = fmt.decode(fmt.encode(x))
        assert abs(back - x) <= fmt.ulp(x) / 2


@pytest.mark.parametrize("name", VARIANTS)
def test_specials(name):
    fmt = get(name)
    assert fmt.decode(fmt.encode(0.0)) == 0
    assert fmt.to_float(fmt.encode(-0.0)) == -0.0
    assert fmt.decode(fmt.encode(float("inf"))) == "inf"
    assert fmt.decode(fmt.encode(float("-inf"))) == "-inf"
    assert fmt.decode(fmt.encode(float("nan"))) == "nan"
    assert fmt.decode(0x3FC00000) == "inf"          # E = 255, m = 0
    assert fmt.decode(0x3FFFFFFF) == "nan"          # E = 255, m = all ones
    assert fmt.decode(0xBFC00000) == "-inf"          # same, sign bit set


@pytest.mark.parametrize("name", VARIANTS)
def test_overflow_and_underflow(name):
    fmt = get(name)
    assert fmt.decode(fmt.encode(Fraction(10) ** 40)) == "inf"
    assert fmt.decode(fmt.encode(Fraction(1, 10 ** 60))) == 0


@pytest.mark.parametrize("name", VARIANTS)
def test_zone_edges(name):
    fmt = get(name)
    for v in (Fraction(1), Fraction(127), Fraction("127.9999"), Fraction("1.0000001")):
        back = fmt.decode(fmt.encode(v))
        assert abs(back - v) <= fmt.ulp(v) / 2
    # just outside the zone the ring class is not used
    for v in (Fraction(128), Fraction("127.5"), Fraction("0.5")):
        code = fmt.encode(v)
        assert (code >> 30) & 1 == 0, f"{v} must be BODY, not RING"


@pytest.mark.parametrize("name", VARIANTS)
def test_encoder_never_emits_the_reserved_ring_codes(name):
    fmt = get(name)
    for x in datasets.near_integer(400):
        code = fmt.encode(x)
        if (code >> 30) & 1:
            assert code & ((1 << 23) - 1) != 0, "r = 0 is reserved"
            assert (code >> 23) & 0x7F != 0, "n = 0 is reserved"


@pytest.mark.parametrize("name", VARIANTS)
def test_every_finite_value_is_dyadic_so_exact_sum_works(name):
    fmt = get(name)
    acc = ExactSum()
    exact = Fraction(0)
    for x in datasets.market_cents(120):
        acc.add_code(fmt, fmt.encode(x))
        exact += fmt.decode(fmt.encode(x))
    assert acc.value == exact


def test_one_class_bit_buys_one_significand_bit():
    for name in VARIANTS:
        assert get(name).capabilities()["significand_bits"] == 22
    assert get("a21h14").capabilities()["significand_bits"] == 21


@pytest.mark.parametrize("name", VARIANTS)
def test_random_codes_never_crash(name):
    fmt = get(name)
    for _ in range(2000):
        fmt.decode(RNG.randrange(0, 1 << 32))
