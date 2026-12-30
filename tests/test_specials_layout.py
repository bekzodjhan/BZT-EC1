"""Special values are layout-dependent, and two implementations shared one wrong constant.

F-S5 (found by the independent encoder): `a21h14_n9` encoded `+inf` — and every overflow — as
`0x3FE00000`, which under the N=9 layout (E = 10, M = 19, bias 511) decodes to **2^512**. The
Python engine and the C core both hardcoded the E=8/M=21 constant, so the C↔Python parity suite
agreed and could not see it. Only a decoder/encoder derived from the layout caught it.
"""
from __future__ import annotations

from fractions import Fraction

import pytest

import modules  # noqa: F401
from core import get

CASES = {
    # name: (inf code, max finite exponent of the BODY field)
    "a21h14": 0x3FE00000,
    "a21h14_n9": 0x3FF80000,
    "a21h1h": 0x3FC00000,
    "a21h1u": 0x3FC00000,
}
BIG = Fraction(2) ** 2000


@pytest.mark.parametrize("name,inf_code", CASES.items())
def test_infinity_is_the_layout_s_own_code(name, inf_code):
    fmt = get(name)
    assert fmt.encode(float("inf")) == inf_code
    assert fmt.encode(float("-inf")) == inf_code | 0x80000000
    assert fmt.encode(BIG) == inf_code, "overflow must reach infinity, not a finite number"
    assert fmt.encode(-BIG) == inf_code | 0x80000000
    assert fmt.decode(inf_code) == "inf"
    assert fmt.is_canonical(inf_code)


@pytest.mark.parametrize("name,inf_code", CASES.items())
def test_overflow_roundtrip_is_not_finite(name, inf_code):
    fmt = get(name)
    got = fmt.decode(fmt.encode(BIG))
    assert got == "inf", f"{name}: overflow came back as {got!r}"


@pytest.mark.parametrize("name", CASES)
def test_ties_follow_the_documented_rule(name):
    """F-S6: on an exact tie the encoder kept the first candidate (odd LSB); the spec says the
    nearest value, then the lowest class rank, then an even payload."""
    fmt = get(name)
    one_bit = name.startswith("a21h1")
    shift = 23 if one_bit else 22
    class_bit = 1 << 30 if one_bit else 0
    cls_shift = 30 if one_bit else 29
    for r in (5, 9, 17, 1023, 65_531):
        lo = fmt.decode(class_bit | (1 << shift) | r)
        hi = fmt.decode(class_bit | (1 << shift) | (r + 1))
        if isinstance(lo, str) or isinstance(hi, str):
            continue
        mid = (lo + hi) / 2
        code = fmt.encode(mid)
        ring_cls = (class_bit | (1 << shift)) >> cls_shift
        chosen_cls = code >> cls_shift
        if chosen_cls == ring_cls:                  # a ring code won the tie: payload must be even
            assert code & 1 == 0, f"{name}: tie at r={r} chose odd code {code:#010x}"
        else:
            assert chosen_cls < ring_cls, f"{name}: tie broke towards a higher class rank"


def test_native_path_agrees_on_infinity():
    _native = pytest.importorskip("formats._native")
    if not _native.available():
        pytest.skip("csrc/libbzt.so is not built")
    fmt = get("a21h14")
    for value in (float("inf"), float("-inf"), 1e300, -1e300):
        assert _native.encode(value) == fmt.encode(value)
