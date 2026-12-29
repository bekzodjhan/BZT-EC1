"""Regression: F-A16 — exact accumulation must read A21H codes, not binary32 fields.

In BZT-CE32 v1.3 `code_m_e` read sign/exponent/fraction at the IEEE binary32 positions, so
an A21H code was silently reinterpreted:

    ExactAccum().add_code_product(0x004B0001, 0x3F800000).exact
    -> 6.887663613147805e-39        (wrong, no error)

The fix routes every code through `dyadic()`, which reports the real exponent. This test keeps
it fixed.
"""
from fractions import Fraction

import modules  # noqa: F401
from core import get
from modules.compute import ExactSum, dot_codes

HULL_FINE = 0x004B0001          # class 00, g = 20, value 1.0000002384222171
UNIFORM = 0x4D6000              # class 10, a value inside [1, 2)
BUGGY_RESULT = 6.887663613147805e-39


def test_hull_code_times_one_is_the_value_not_6_89e_39():
    fmt = get("a21h14")
    value = fmt.decode(HULL_FINE)
    assert float(value) == 1.0000002384222171
    acc = ExactSum()
    acc.add_product_codes(fmt, HULL_FINE, fmt.encode("1"))
    assert acc.value == value
    assert float(acc.value) != BUGGY_RESULT


def test_every_hull_exponent_is_exact():
    fmt = get("a21h14")
    for g in range(32):
        payload = (1 << 22) | ((31 - g) << 16) | 1
        code = payload                                  # class 00
        value = fmt.decode(code)
        acc = ExactSum()
        acc.add_code(fmt, code)
        assert acc.value == value, g
        assert float(value) - 1 > 0


def test_dot_of_a_thousand_tenths_is_exact():
    fmt = get("a21h14")
    code = fmt.encode("0.1")
    value = fmt.decode(code)
    got = dot_codes(fmt, [code] * 1000, [fmt.encode("1")] * 1000)
    assert got == value * 1000
