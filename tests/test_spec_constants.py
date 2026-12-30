"""The constants quoted in `docs/FORMAT_SPEC.md` must be the ones the code produces.

The spec now makes numeric promises — finest hull step `2^-49` for `a21h14`, `2^-51` for `a21h1*`,
`2^-47` for `a21h14_n9`, subnormals `m * 2^-147` / `2^-148` / `2^-530`. A spec that no test reads
drifts; these tests read it.
"""
from __future__ import annotations

from fractions import Fraction

import pytest

import modules  # noqa: F401
from core import get

P = lambda k: Fraction(2) ** k  # noqa: E731


@pytest.mark.parametrize("name,code_lo,code_hi,step", [
    ("a21h14", 0x1FFFFFE, 0x1FFFFFF, P(-49)),
    ("a21h1h", 0x7FFFFFFE, 0x7FFFFFFF, P(-50)),
    ("a21h14_n9", 0x1FFFFFE, 0x1FFFFFF, P(-47)),
])
def test_finest_ring_step(name, code_lo, code_hi, step):
    fmt = get(name)
    assert fmt.decode(code_hi) - fmt.decode(code_lo) == step


@pytest.mark.parametrize("name,code,value", [
    ("a21h14", 0x20000001, P(-147)),
    ("a21h14", 0x20200000, P(-126)),
    ("a21h1h", 0x00000001, P(-148)),
    ("a21h1h", 0x00400000, P(-126)),
    ("a21h14_n9", 0x20000001, P(-529)),
])
def test_subnormal_and_min_normal(name, code, value):
    assert get(name).decode(code) == value


def test_uniform_ring_step_is_constant():
    fmt = get("a21h1u")
    assert fmt.decode(0x7FFFFFFF) - fmt.decode(0x7FFFFFFE) == P(-23)
    zoned = fmt.decode((1 << 30) | (127 << 23))
    assert zoned == 127
    assert fmt.decode((1 << 30) | ((127 << 23) | 1)) - zoned == P(-23)


def test_zone_widths_are_the_documented_ones():
    assert get("a21h14").decode(0x00000000 + (127 << 22)) == 127        # n = 127, r = 0
    assert get("a21h14_n9").decode(511 << 20) == 511
    assert get("a21h1h").decode((1 << 30) | (127 << 23)) == 127
    assert get("a21h1u").decode((1 << 30) | (127 << 23)) == 127
