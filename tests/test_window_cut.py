"""The +-1 ring window must emit exactly what the wider +-2 window emitted.

`results/ring_window.csv` shows the true nearest code is never more than one code away from the
seed, which is what licenses the narrower window; this test guards the other direction — that
narrowing it changed no code, including the tie-break. `benchmarks/window_cut.py` runs the same
comparison over 40,000 values on demand.
"""
import pytest

from benchmarks.window_cut import main


@pytest.mark.parametrize("count", [2000])
def test_narrow_window_matches_the_wide_one(count):
    assert main(count) == 0
