"""Order: code order must agree with value order, or a sort key must restore it."""
import random

import pytest

import modules  # noqa: F401
from core import get
from modules.numeric.a21h import sort_key

RNG = random.Random(99)


def _finite(fmt, code):
    v = fmt.decode(code)
    return None if isinstance(v, str) else v


def test_a21h_sort_key_is_exact_value_order():
    fmt = get("a21h14")
    codes = [RNG.randrange(0, fmt.max_code + 1) for _ in range(4000)]
    values = {c: _finite(fmt, c) for c in codes}
    for _ in range(20000):
        a, b = RNG.choice(codes), RNG.choice(codes)
        va, vb = values[a], values[b]
        if va is None or vb is None or va == vb:
            continue
        ka, kb = sort_key(a), sort_key(b)
        assert (ka < kb) == (va < vb), (hex(a), hex(b), float(va), float(vb))


def test_a21h_nan_sorts_last():
    fmt = get("a21h14")
    nan_code = 0x7FFFFFFF
    assert fmt.decode(nan_code) == "nan"
    for code in (0x20000000, 0xA0000000, 0x3FE00000, 0xBFE00000, 0x0049AD7F):
        assert sort_key(nan_code) > sort_key(code)


@pytest.mark.parametrize("name", ("p24", "q1616"))
def test_baseline_code_order_matches_value_order(name):
    fmt = get(name)
    for _ in range(4000):
        a = RNG.randrange(0, fmt.max_code + 1)
        b = RNG.randrange(0, fmt.max_code + 1)
        va, vb = _finite(fmt, a), _finite(fmt, b)
        if va is None or vb is None or va == vb:
            continue
        if name == "p24":                      # IEEE: sign-magnitude, flipped for negatives
            ka = (~a & 0xFFFFFFFF) if a & 0x80000000 else a | 0x80000000
            kb = (~b & 0xFFFFFFFF) if b & 0x80000000 else b | 0x80000000
        else:                                  # fixed point: two's complement
            ka = a - (1 << 32) if a & 0x80000000 else a
            kb = b - (1 << 32) if b & 0x80000000 else b
        assert (ka < kb) == (va < vb), (name, hex(a), hex(b))


def test_a21h_encode_is_monotone():
    """x1 < x2 must never produce a decoded value that goes backwards."""
    fmt = get("a21h14")
    xs = sorted({fmt.decode(fmt.encode(x)) for x in
                 (0.5 + i / 512 for i in range(2000))})
    for lo, hi in zip(xs, xs[1:]):
        assert lo < hi
