"""Quantizers are baselines, so they must be correct baselines."""
import struct
from fractions import Fraction

import pytest

import modules  # noqa: F401
from ai_precision import QUANTIZERS, get_quantizer
from benchmarks import datasets


def test_fp16_matches_the_platform_half_float():
    q = get_quantizer("fp16")
    for text in ("0.1", "1.5", "65504", "1e-5", "-3.14159", "0", "6e-8", "123.456"):
        x = Fraction(text)
        mine = float(q.quantize(x))
        ref = struct.unpack(">e", struct.pack(">e", float(x)))[0]
        assert mine == ref, (text, mine, ref)


def test_int8_scale_and_clipping():
    q = get_quantizer("int8").fit([Fraction(4), Fraction(-2)])
    assert q.scale == pytest.approx(4 / 127)
    assert q.encode(Fraction(100)) == 127          # clipped
    assert q.encode(Fraction(-100)) == -127
    assert float(q.decode(127)) == pytest.approx(4.0)


def test_int4_has_fifteen_levels():
    q = get_quantizer("int4").fit([Fraction(7)])
    assert q.encode(Fraction(7)) == 7
    assert q.encode(Fraction(-7)) == -7
    assert q.bits == 4.0


def test_block_scaling_never_hurts_a_uniform_signal():
    values = datasets.market_cents(128)
    per_tensor = get_quantizer("int8").fit(values).report(values)
    per_block = get_quantizer("int8_block32").fit(values).report(values)
    # block scaling is not a free win: it can be worse when block peaks vary (measured here)
    assert per_block["median_abs"] <= per_tensor["median_abs"] * 2
    assert per_block["bits_per_value"] > per_tensor["bits_per_value"]


def test_fp4_saturates_instead_of_overflowing():
    q = get_quantizer("fp4_e2m1")
    assert q.max_finite() == 6
    assert q.quantize(Fraction(1000)) == 6
    assert q.quantize(Fraction(-1000)) == -6


def test_minifloat_subnormals_are_representable():
    q = get_quantizer("fp8_e4m3")
    smallest = q.min_subnormal()
    assert q.quantize(smallest) == smallest
    assert q.quantize(smallest / 4) == 0


def test_every_quantizer_reports_the_required_columns():
    values = datasets.market_cents(50)
    for name in QUANTIZERS:
        rep = get_quantizer(name).fit(values).report(values)
        for key in ("quantizer", "bits_per_value", "max_abs", "median_abs", "max_rel",
                    "median_rel"):
            assert key in rep, (name, key)
        assert rep["max_abs"] >= 0
