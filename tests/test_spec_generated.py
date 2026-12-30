"""Phase 1 gate: the spec is the source of truth, and every language agrees with it.

The generator (`tools/spec_gen.py`) never reads the engine — it derives the constants and the
golden vectors from `spec/a21h14.json`. This module is the other half: it checks that the engine,
the native library and the generated constants all match the spec, and that nobody hand-edited a
generated file.
"""

import csv
import importlib
import json
import math
import pathlib
import subprocess
import sys

import pytest

import modules  # noqa: F401
from core import get

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import spec_gen  # noqa: E402

layout = importlib.import_module("generated.a21h14_layout")
GOLDEN = ROOT / "spec" / "golden_vectors.csv"


def test_spec_validates():
    spec, _hash = spec_gen.load()
    spec_gen.validate(spec)


def test_generated_files_are_fresh():
    result = subprocess.run([sys.executable, str(ROOT / "tools" / "spec_gen.py"), "--check"],
                            capture_output=True, text=True, cwd=ROOT)
    assert result.returncode == 0, result.stdout + result.stderr


def test_engine_matches_the_generated_constants():
    engine = get("a21h14").engine
    hull = engine.hull
    assert hull.F == layout.F
    assert hull.N == layout.N
    assert hull.M == layout.M
    assert hull.E == layout.E_BITS
    assert hull.hull_s == layout.HULL_SHIFT_BITS
    assert hull.bias == layout.BIAS
    assert layout.CLASS_SHIFT == hull.F + hull.N == 29
    assert layout.CANON_INF == get("a21h14").engine.canon_inf


def test_c_header_matches_the_generated_python():
    """One spec, two languages: the emitted header must say what the emitted module says."""
    header = (ROOT / "generated" / "a21h14_layout.h").read_text()
    for key, value in vars(layout).items():
        if key.startswith("_") or isinstance(value, str):
            continue
        if key.endswith("_MASK") or key.startswith("CANON"):
            assert f"#define BZT_{key} 0x{value:08X}u" in header, key
        else:
            assert f"#define BZT_{key} {value}u" in header, key


def _norm(value):
    """Normalise a decoded value: `Format.decode` gives a Fraction or 'nan'/'inf'/'-inf'."""
    if isinstance(value, str):
        return value
    value = float(value)
    if math.isnan(value):
        return "nan"
    if math.isinf(value):
        return "inf" if value > 0 else "-inf"
    return value


def _golden_rows():
    with GOLDEN.open() as fh:
        rows = [row for row in csv.DictReader(line for line in fh if not line.startswith("#"))]
    assert len(rows) >= 12
    return rows


def test_golden_vectors_match_the_engine():
    """Encode: the engine's code equals the spec's code. Decode: the engine's value equals the
    value the *spec* says that code means (the `decode_selfcheck` column)."""
    fmt = get("a21h14")
    for row in _golden_rows():
        value = float(row["input"])
        expected = int(row["expected_code"], 16)
        assert fmt.encode(value) == expected, (
            row["name"], hex(fmt.encode(value)), row["expected_code"])
        spec_value = row["decode_selfcheck"]
        want = spec_value if spec_value in ("nan", "inf", "-inf") else float(spec_value)
        assert _norm(fmt.decode(expected)) == _norm(want), (row["name"], fmt.decode(expected), want)
        if want == 0.0:            # the sign of zero lives only in the code, not in the Fraction
            assert bool(expected >> 31) == (math.copysign(1.0, value) < 0), row["name"]


def test_golden_vectors_match_the_native_library():
    native = pytest.importorskip("formats._native")
    if not native.available():
        pytest.skip("csrc/libbzt.so is not built")
    for row in _golden_rows():
        value = float(row["input"])
        expected = int(row["expected_code"], 16)
        assert native.encode(value) == expected, row["name"]
        spec_value = row["decode_selfcheck"]
        want = spec_value if spec_value in ("nan", "inf", "-inf") else float(spec_value)
        assert _norm(native.decode(expected)) == _norm(want), (
            row["name"], native.decode(expected), want)


def test_the_spec_says_what_the_inventory_says():
    """The inventory reads the C sources; the spec is generated from nothing but itself."""
    inventory = json.loads(json.dumps(subprocess.run(
        [sys.executable, str(ROOT / "tools" / "layout_inventory.py")],
        capture_output=True, text=True, cwd=ROOT).stdout, ensure_ascii=False))
    assert "identical" in inventory
