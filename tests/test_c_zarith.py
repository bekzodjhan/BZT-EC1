"""The C arithmetic against the Python reference: bit for bit, including the specials.

`csrc/zarith.c` rounds through the same rule as the encoder (nearest, ties to even) but on fixed-size
bignums instead of Fractions, so a disagreement is a bug in one of the two, never a tolerance
question. `BZT_REQUIRE_NATIVE=1` turns a missing build into a failure (same rule as
`tests/test_c_zfamily.py`).
"""
import os
import random

import pytest

import modules  # noqa: F401
from core import get

_native = pytest.importorskip("formats._native")

if not _native.available() or not hasattr(_native._load(), "z_add"):
    message = "csrc/libbzt.so has no Z arithmetic (make -C csrc libbzt.so)"
    if os.environ.get("BZT_REQUIRE_NATIVE"):
        raise RuntimeError(f"BZT_REQUIRE_NATIVE is set but {message}")
    pytest.skip(message, allow_module_level=True)

MEMBERS = ("z4", "z16", "z64", "z128")
OPS = ("add", "sub", "mul", "div")
RNG = random.Random(4242)


def _pool(n=3000):
    """Codes across every mode, both signs, plus the specials and the non-canonical corners."""
    specials = [0x00000000, 0x80000000, 0x60000000, 0xE0000000,
                _native.z_encode("z128", float("inf")),
                _native.z_encode("z128", float("-inf"))]
    # mode 00 with E >= 127 is non-canonical, mode 01 above the zone capacity too
    corners = [0x0FE00000, 0x0FFFFFFF, 0x1FFFFFFF, 0x3FFFFFFF, 0x40000000, 0x5FFFFFFF]
    out = specials + corners
    for _ in range(n):
        pick = RNG.random()
        if pick < 0.4:
            out.append(RNG.getrandbits(23))                       # subnormal / small
        elif pick < 0.7:
            out.append(0x20000000 | RNG.getrandbits(29))          # zone
        else:
            out.append(0x40000000 | RNG.getrandbits(29))          # large
        if RNG.random() < 0.5:
            out[-1] |= 0x80000000
    return out


POOL = {name: _pool() for name in MEMBERS}


def _py(fmt, op, a, b):
    return getattr(fmt, op)(a, b)


@pytest.mark.parametrize("name", MEMBERS)
@pytest.mark.parametrize("op", OPS)
def test_operation_matches_python(name, op):
    fmt = get(name)
    pool = POOL[name]
    for _ in range(1200):
        a, b = RNG.choice(pool), RNG.choice(pool)
        assert _native.z_arithmetic(name, op, a, b) == _py(fmt, op, a, b), (name, op, hex(a), hex(b))


@pytest.mark.parametrize("name", MEMBERS)
def test_specials_match_python(name):
    fmt = get(name)
    inf = _native.z_encode(name, float("inf"))
    ninf = _native.z_encode(name, float("-inf"))
    nan = 0x60000000
    zero, nzero = 0x00000000, 0x80000000
    one = _native.z_encode(name, 1.0)
    for a, b in ((inf, ninf), (inf, inf), (ninf, ninf), (nan, one), (inf, zero), (zero, inf),
                 (zero, zero), (zero, nzero), (nzero, nzero), (nzero, one), (inf, ninf),
                 (one, zero), (nzero, zero), (nan, nan), (inf, nzero), (nzero, inf)):
        for op in OPS:
            assert _native.z_arithmetic(name, op, a, b) == _py(fmt, op, a, b), (name, op, hex(a), hex(b))


@pytest.mark.parametrize("name", MEMBERS)
def test_neg_matches_python(name):
    fmt = get(name)
    for code in POOL[name]:
        assert _native.z_arithmetic(name, "sub", code, 0x00000000) == fmt.sub(code, 0x00000000)
        assert _native.z_arithmetic(name, "sub", 0x00000000, code) == fmt.sub(0x00000000, code)


@pytest.mark.parametrize("name", MEMBERS)
@pytest.mark.parametrize("n", (0, 1, 2, 7, 33, 257, 1000))
def test_sum_and_dot_match_python(name, n):
    fmt = get(name)
    pool = POOL[name]
    xs = [RNG.choice(pool) for _ in range(n)]
    ys = [RNG.choice(pool) for _ in range(n)]
    assert _native.z_sum(name, xs) == fmt.sum(xs), (name, n)
    assert _native.z_dot(name, xs, ys) == fmt.dot(xs, ys), (name, n)
    assert _native.z_dot(name, xs, ys, naive=True) == fmt.dot_naive(xs, ys), (name, n)


@pytest.mark.parametrize("name", MEMBERS)
def test_dot_of_infinities_and_nans_matches_python(name):
    fmt = get(name)
    pool = POOL[name]
    inf = _native.z_encode(name, float("inf"))
    nan = 0x60000000
    cases = [
        ([inf, inf], [inf, inf]),
        ([inf, 0x00000000], [0x00000000, 0x00000000]),
        ([nan], [0x00000000]),
        ([inf], [-inf & 0xFFFFFFFF]),
        ([0x00000000] * 5, [0x00000000] * 5),
    ]
    for xs, ys in cases:
        assert _native.z_dot(name, xs, ys) == fmt.dot(xs, ys), (name, xs, ys)
    for _ in range(200):
        xs = [RNG.choice(pool) for _ in range(5)]
        ys = [RNG.choice(pool) for _ in range(5)]
        assert _native.z_dot(name, xs, ys) == fmt.dot(xs, ys)


def _skeleton_codes():
    """One code per exponent in every mode, with the extreme payloads, both signs."""
    out = []
    for e in (0, 1, 2, 63, 126, 127, 128, 254, 255):
        for m in (0, 1, (1 << 21) - 1):
            out.append((e << 21) | m)
    for p in (0, 1, (1 << 28), (1 << 28) + 1, (1 << 29) - 1):
        out.append((1 << 29) | p)
    for e in (0, 1, 60, 120, 126, 127):
        for m in (0, 1, (1 << 22) - 1):
            out.append((2 << 29) | (e << 22) | m)
    out += [0x60000000, 0xE0000000]
    return out + [c | 0x80000000 for c in out]


SKELETON = _skeleton_codes()


@pytest.mark.parametrize("name", MEMBERS)
@pytest.mark.parametrize("op", OPS)
def test_every_exponent_matches_python(name, op):
    fmt = get(name)
    partners = [0x00000000, 0x80000000, _native.z_encode(name, 1.0), 0x60000000,
                _native.z_encode(name, float("inf"))] + SKELETON[:8]
    for a in SKELETON:
        for b in partners:
            assert _native.z_arithmetic(name, op, a, b) == _py(fmt, op, a, b), (name, op, hex(a), hex(b))
