"""A third decoder, in a second language: integer-only C++ written from `spec/a21h14.json`.

The repository already had two Python decoders — the engine (`modules/numeric/engine`) and the
spec-written independent one (`modules/numeric/independent.py`, checked by
`tests/test_independent_decoder.py`). This adds the language the execution roadmap asks for
(Phase 3: "Kotlin or C++"), with a third implementation strategy:

* **integer only.** Every finite value of this format is `sig * 2^exp` with `sig < 2^51` and
  `-148 <= exp <= 106`, so `tools/refdec/refdec.cpp` never uses a floating-point type. A
  double-based decoder cannot tell a correct answer from a value that merely rounds to it.
* **geometry recomputed** from the level index rather than looked up.

Comparison is exact rational equality against the engine's `Fraction` decoder, not a tolerance.
"""

import csv
import pathlib
import random
import subprocess
from fractions import Fraction

import pytest

import modules  # noqa: F401
from core import get

ROOT = pathlib.Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools" / "refdec" / "refdec.cpp"
BINARY = ROOT / "tools" / "refdec" / "refdec"


@pytest.fixture(scope="module")
def refdec():
    if subprocess.run(["which", "g++"], capture_output=True).returncode != 0:
        pytest.skip("g++ is not available")
    build = subprocess.run(["g++", "-O2", "-std=c++17", "-Wall", "-Wextra", "-Werror",
                            "-o", str(BINARY), str(SOURCE)], capture_output=True, text=True)
    assert build.returncode == 0, build.stderr
    return BINARY


def _run(binary, codes):
    payload = "\n".join(f"0x{c:08x}" for c in codes) + "\n"
    out = subprocess.run([str(binary), "--stdin"], input=payload, capture_output=True, text=True)
    assert out.returncode == 0, out.stderr
    lines = out.stdout.splitlines()
    assert len(lines) == len(codes)
    return lines


def _parse(line):
    if line in ("nan", "inf", "-inf"):
        return line
    sig, exp = line.split()
    return Fraction(int(sig)) * Fraction(2) ** int(exp)


def _compare(binary, codes):
    lines = _run(binary, codes)
    for code, line in zip(codes, lines):
        want = get("a21h14").decode(code)
        want = want if isinstance(want, str) else Fraction(want)
        got = _parse(line)
        if isinstance(want, Fraction) and want == 0:
            assert got == 0, f"{code:#010x}: {line} vs {want}"
            continue
        assert got == want, f"{code:#010x}: refdec {line} vs engine {want}"


def test_golden_vectors(refdec):
    rows = [r for r in csv.DictReader(
        line for line in (ROOT / "spec" / "golden_vectors.csv").read_text().splitlines()
        if not line.startswith("#"))]
    _compare(refdec, [int(r["expected_code"], 16) for r in rows])


def test_structured_sweep(refdec):
    """Every class, both ring grids, both sides of the centre, the level boundaries."""
    codes = []
    for n in (0, 1, 2, 3, 63, 126, 127):
        for r in (0, 1, 2, 3, 1 << 15, (1 << 21) - 1, 1 << 21, (1 << 21) + 1,
                  (1 << 22) - 2, (1 << 22) - 1):
            codes.append((0 << 29) | (n << 22) | r)
            codes.append((2 << 29) | (n << 22) | r)
    for e in (0, 1, 2, 3, 126, 127, 128, 253, 254, 255):
        for m in (0, 1, 2, (1 << 20), (1 << 21) - 1):
            codes.append((1 << 29) | (e << 21) | m)
    codes += [0x7FFFFFFF, 0xFFFFFFFF, 0x60000000, 0xE0000000, 0x00000000, 0x80000000]
    _compare(refdec, codes)


def test_random_codes(refdec):
    rng = random.Random(2026)
    _compare(refdec, [rng.getrandbits(32) for _ in range(50000)])


def test_a_contiguous_block(refdec):
    """The first 65,536 codes: one whole level-31 half-cell, where the geometry is most fragile."""
    _compare(refdec, list(range(1 << 16)))


def test_one_code_per_hull_level(refdec):
    """A wrong level formula cannot hide in a random sample if every level is visited."""
    codes = []
    for j in range(0, 1 << 21, (1 << 21) // 512):
        codes.append((1 << 22) | j)
        codes.append((1 << 22) | ((1 << 22) - 1 - j))
    _compare(refdec, codes)


def test_every_code_is_decodable(refdec):
    """Total by design: no code may crash, hang or be silently skipped."""
    rng = random.Random(7)
    codes = [rng.getrandbits(32) for _ in range(5000)]
    lines = _run(refdec, codes)
    assert len(lines) == len(codes)
    assert all(line == "nan" or line in ("inf", "-inf") or len(line.split()) == 2
               for line in lines)
