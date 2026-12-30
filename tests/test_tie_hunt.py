"""The seam values the random parity test cannot reach: exact ties between candidates.

`tests/test_native_parity.py` sends random values, and a midpoint between two codes is measure
zero, so the tie-break rules are only exercised by values built for it. This runs the same
generator as `benchmarks/tie_hunt.py` on a small grid, which keeps it fast enough for CI.
"""
import os
from fractions import Fraction

import pytest

import modules  # noqa: F401
from benchmarks.tie_hunt import build_values, canonical_key, rivals
from core import get

_native = pytest.importorskip("formats._native")

if not _native.available():
    message = "csrc/libbzt.so is not built (make -C csrc libbzt.so)"
    if os.environ.get("BZT_REQUIRE_NATIVE"):
        raise RuntimeError(f"BZT_REQUIRE_NATIVE is set but {message}")
    pytest.skip(message, allow_module_level=True)


def test_encoder_is_canonical_at_every_candidate_seam():
    fmt = get("a21h14")
    engine = fmt.engine
    values = build_values(engine, per_grid=10)
    assert len(values) >= 40
    for kind, x in values:
        code = fmt.encode(x)
        assert code == _native.encode(x), (kind, x)
        best = min(canonical_key(err, c) for c, err in rivals(engine, Fraction(x)))
        assert code == best[3], (kind, x, hex(code), hex(best[3]))
