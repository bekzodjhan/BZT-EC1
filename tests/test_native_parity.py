"""C path vs Python reference: bit-for-bit, or the library is not used.

The suite skips without the shared library, which is right for a laptop and wrong for CI — a skip
looks green, so a build step that quietly stopped producing `libbzt.so` would hide the loss of the
C path (finding F-A15). CI therefore sets `BZT_REQUIRE_NATIVE=1`, and this module then fails.
"""
import os
import random

import pytest

import modules  # noqa: F401
from core import get

_native = pytest.importorskip("formats._native")

if not _native.available():
    message = "csrc/libbzt.so is not built (make -C csrc libbzt.so)"
    if os.environ.get("BZT_REQUIRE_NATIVE"):
        raise RuntimeError(f"BZT_REQUIRE_NATIVE is set but {message}")
    pytest.skip(message, allow_module_level=True)

A21H = get("a21h14")
RNG = random.Random(2718)


def test_encode_matches_python():
    for _ in range(20000):
        x = RNG.uniform(-300, 300) * (10.0 ** RNG.randrange(-10, 10))
        assert A21H.encode(x) == _native.encode(x), x


def test_decode_matches_python():
    for _ in range(20000):
        code = RNG.randrange(0, 1 << 32)
        py = A21H.to_float(code)
        c = _native.decode(code)
        assert (py != py and c != c) or py == c, hex(code)


def test_special_values_agree():
    for x in (0.0, -0.0, float("inf"), float("-inf"), float("nan")):
        assert A21H.encode(x) == _native.encode(x)


def test_boundary_codes_agree():
    for code in (0, 1, 0x1FFFFFFF, 0x20000000, 0x3FE00000, 0x7FFFFFFF, 0x80000000,
                 0xBFE00000, 0xFFFFFFFF):
        py, c = A21H.to_float(code), _native.decode(code)
        assert (py != py and c != c) or py == c
