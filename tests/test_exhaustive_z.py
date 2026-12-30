"""Every code of a Z member must decode, order correctly and keep its value.

The full sweep is 2^32 codes per member (~90 s each) and lives in `bzt-ec1 exhaustive --z`. This
suite runs a bounded prefix with stride 1 — the subnormal and small-mode ranges, which is where
the exponent arithmetic lives — and then the top of the positive half, where the zone and the
overflow payloads are. A full run is recorded in `results/exhaustive_z.csv`.
"""

import os
import subprocess

import pytest

import modules  # noqa: F401
from benchmarks import exhaustive

if not exhaustive.available_z():
    try:
        exhaustive.build_z()
    except (OSError, subprocess.CalledProcessError) as exc:  # pragma: no cover
        message = f"csrc/exhaustive_z is not built ({exc})"
        if os.environ.get("BZT_REQUIRE_NATIVE"):
            raise RuntimeError(message)
        pytest.skip(message, allow_module_level=True)

PREFIX = 3_000_000


@pytest.mark.parametrize("name", exhaustive.Z_FORMATS)
def test_low_codes_are_ordered_and_canonical(name):
    r = exhaustive.sweep_z(name, stride=1, limit=PREFIX)
    assert r["ok"], r["problems"]
    assert r["codes"] == PREFIX
    assert r["canonical"] == PREFIX, "every code in the subnormal/small prefix must be canonical"
    assert r["zeros"] == 1                      # +0 only: the negative half is not in this range


@pytest.mark.parametrize("name", exhaustive.Z_FORMATS)
def test_high_codes_keep_their_value(name):
    """The zone and overflow payloads sit at the top of the positive half."""
    # the last quarter of the code space: zone top, overflow payloads and the NaN block
    out = subprocess.run([str(exhaustive.Z_BINARY), "--format", name,
                          "--shard", "3", "4", "--stride", "1"],
                         capture_output=True, text=True, timeout=1800)
    assert out.returncode == 0, out.stderr[:400]
    row = out.stdout.splitlines()[1].split(",")
    codes, canonical, noncanonical, checked = (int(x) for x in row[4:8])
    order, mismatch, lost = (int(x) for x in row[16:19])
    assert codes == (1 << 32) // 4
    assert order == 0 and mismatch == 0 and lost == 0
    assert canonical + noncanonical == checked
