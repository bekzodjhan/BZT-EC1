"""The ZFP baseline must be real, or absent with a reason - never guessed."""
import pytest

import modules  # noqa: F401
from benchmarks import datasets
from compression import zfp

if not zfp.available():
    pytest.skip("zfpy is not installed (pip install zfpy)", allow_module_level=True)


def test_accuracy_mode_meets_its_tolerance():
    values = datasets.market_cents(400)
    r = zfp.roundtrip(values, mode="accuracy", tolerance=2.0 ** -20)
    assert r.max_abs_error <= 2.0 ** -20 * 1.001
    # ZFP may need *more* than 32 bits/value at this tolerance; that is a finding, not a bug
    assert 0 < r.bits_per_value < 64


def test_rate_mode_hits_the_requested_rate():
    values = dict(datasets.all_sets(400))["domain_telemetry"]
    for rate in (8, 16):
        r = zfp.roundtrip(values, mode=f"rate{rate}")
        assert abs(r.bits_per_value - rate) < 0.5


def test_error_falls_as_the_rate_rises():
    values = dict(datasets.all_sets(400))["domain_simulation"]
    low = zfp.roundtrip(values, mode="rate8")
    high = zfp.roundtrip(values, mode="rate16")
    assert high.max_abs_error < low.max_abs_error


def test_unknown_mode_is_refused():
    with pytest.raises(ValueError):
        zfp.roundtrip(datasets.market_cents(10), mode="magic")
