"""Special values and exact boundaries, per format."""
from fractions import Fraction

import pytest

import modules  # noqa: F401
from core import BztError, EncodeError, InvalidCode, get


def test_a21h_canonical_codes():
    fmt = get("a21h14")
    assert fmt.encode("0") == 0x20000000
    assert fmt.encode("-0") == 0xA0000000
    assert fmt.encode(float("inf")) == 0x3FE00000
    assert fmt.encode(float("-inf")) == 0xBFE00000
    assert fmt.decode(0x7FFFFFFF) == "nan"
    assert fmt.decode(0x3FE00000) == "inf"
    assert fmt.decode(0xBFE00000) == "-inf"


def test_a21h_zero_signs_are_distinct_but_equal():
    fmt = get("a21h14")
    assert fmt.encode("-0.0") == 0xA0000000
    assert fmt.encode(0.0) == 0x20000000
    assert fmt.decode(0xA0000000) == 0 and fmt.decode(0x20000000) == 0


def test_a21h_subnormal_and_max_finite():
    fmt = get("a21h14")
    assert fmt.decode(0x20000001) == Fraction(1, 1 << 147)      # smallest positive
    assert fmt.encode(Fraction(1, 1 << 147)) == 0x20000001
    assert fmt.encode(Fraction(1, 1 << 150)) == 0x20000000      # underflow to zero
    biggest = fmt.decode(0x3FDFFFFF)
    assert fmt.encode(biggest) == 0x3FDFFFFF
    assert fmt.encode(Fraction(10) ** 39) == 0x3FE00000         # overflow to +inf


def test_a21h_tie_breaks_to_the_even_payload():
    """Outside the zone only BODY exists, so an exact midpoint is a real tie.

    128 and 128 + 2**-14 are adjacent BODY codes; their midpoint is not representable
    anywhere. The tie-break takes the code with the even payload LSB, i.e. m = 0.
    """
    fmt = get("a21h14")
    lo, hi = fmt.encode("128"), fmt.encode(Fraction(128) + Fraction(1, 1 << 14))
    mid = (fmt.decode(lo) + fmt.decode(hi)) / 2
    assert fmt.encode(mid) == lo
    assert lo & 1 == 0


def test_a21h_class_boundaries():
    fmt = get("a21h14")
    assert fmt.encode("1") != fmt.encode("1.0000001")            # both inside the zone
    for value in ("1", "127.9999", "128", "0.5", "1e-3"):
        code = fmt.encode(value)
        assert fmt.validate(code)


def test_p24_specials():
    fmt = get("p24")
    assert fmt.encode(0) == 0x00000000
    assert fmt.encode(-0.0) == 0x80000000
    assert fmt.encode(float("inf")) == 0x7F800000
    assert fmt.encode(float("nan")) & 0x7F800000 == 0x7F800000
    assert fmt.decode(0x00000001) == Fraction(1, 1 << 149)
    assert fmt.decode(0x7F7FFFFF) == Fraction((1 << 24) - 1) * (1 << 104)
    assert fmt.encode(Fraction((1 << 24) - 1) * (1 << 104) * 2) == 0x7F800000


def test_q1616_domain_and_edges():
    fmt = get("q1616")
    assert fmt.decode(0x7FFFFFFF) == Fraction(32767 * 65536 + 65535, 65536)
    assert fmt.decode(0x80000000) == -32768
    with pytest.raises(EncodeError):
        fmt.encode(32768)
    with pytest.raises(EncodeError):
        fmt.encode(-32769)


def test_posit32_nar_and_extremes():
    fmt = get("posit32")
    assert fmt.decode(0x80000000) == "nan"
    assert fmt.encode(0) == 0
    maxpos = fmt.decode(0x7FFFFFFF)
    assert maxpos > 10**36 and maxpos < 10**37
    assert fmt.encode(maxpos) == 0x7FFFFFFF


@pytest.mark.parametrize("name", ("a21h14", "p24", "q1616", "posit32"))
def test_out_of_range_codes_are_rejected(name):
    fmt = get(name)
    for bad in (-1, 1 << 32, 1 << 40):
        with pytest.raises(InvalidCode):
            fmt.decode(bad)
        assert fmt.validate(bad) is False


@pytest.mark.parametrize("name", ("a21h14", "p24", "q1616", "posit32"))
def test_every_32_bit_code_validates(name):
    fmt = get(name)
    for code in (0, 1, 0x7FFFFFFF, 0x80000000, 0xFFFFFFFF, 0x3FE00000):
        assert fmt.validate(code) is True
