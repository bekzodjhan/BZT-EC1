"""C implementation of the Z family vs the Python engine: bit for bit.

The C encoder rounds on exact double arithmetic (every scaling is a power of two and the
`v - 1` subtraction is exact by Sterbenz), so a disagreement is a bug in one of the two, not a
tolerance question. The suite skips without `csrc/libbzt.so`, which is right locally and wrong in
CI, so `BZT_REQUIRE_NATIVE=1` turns a missing build into a failure (same rule as
`tests/test_native_parity.py`).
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

MEMBERS = ("z4", "z16", "z64", "z128")
RNG = random.Random(2029)


def _values(n=6000):
    """Log-uniform magnitudes across the whole range plus the zone boundaries."""
    out = [0.0, -0.0, 1.0, -1.0, 1.5, 2.0, 3.0, 4.0, 16.0, 64.0, 128.0, 127.9999999,
           1.0 - 2.0 ** -30, 1.0 + 2.0 ** -30, 2.0 ** -126, 2.0 ** -149, 2.0 ** -147,
           2.0 ** 127, 1.9e38, 3.4e38]
    for _ in range(n):
        out.append(RNG.uniform(-1, 1) * 10.0 ** RNG.uniform(-40, 38))
    return out


@pytest.mark.parametrize("name", MEMBERS)
def test_encode_matches_python(name):
    fmt = get(name)
    for x in _values():
        assert fmt.encode(x) == _native.z_encode(name, x), (name, x)


@pytest.mark.parametrize("name", MEMBERS)
def test_decode_matches_python(name):
    fmt = get(name)
    for _ in range(6000):
        code = RNG.getrandbits(32)
        py = fmt.to_float(code)
        c = _native.z_decode(name, code)
        assert (py != py and c != c) or py == c, (name, hex(code), py, c)


@pytest.mark.parametrize("name", MEMBERS)
def test_canonicity_matches_python(name):
    fmt = get(name)
    for _ in range(6000):
        code = RNG.getrandbits(32)
        value = fmt.decode(code)
        if isinstance(value, str):
            # every mode-11 code decodes to "nan", but only 0x60000000 is the canonical NaN;
            # +-inf has one canonical code each
            expected = (code == 0x60000000) if value == "nan" else fmt.encode(float(value)) == code
        else:
            expected = fmt.encode(value) == code
        assert _native.z_is_canonical(name, code) == bool(expected), (name, hex(code))


@pytest.mark.parametrize("name", MEMBERS)
def test_specials_match(name):
    for x in (float("inf"), float("-inf"), float("nan")):
        assert _native.z_encode(name, x) == get(name).encode(x), (name, x)


def test_native_roundtrip_is_identity_on_canonical_codes():
    """The C decoder and encoder are inverse on canonical codes for every member."""
    for name in MEMBERS:
        for _ in range(3000):
            code = RNG.getrandbits(32)
            if not _native.z_is_canonical(name, code):
                continue
            value = _native.z_decode(name, code)
            assert _native.z_encode(name, value) == code, (name, hex(code))
