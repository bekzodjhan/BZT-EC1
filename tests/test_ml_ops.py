"""Tensor-op measurements must show the property they claim, not just produce numbers."""
import fractions

import pytest

import modules  # noqa: F401
from benchmarks import ml_ops
from core import get


@pytest.fixture(scope="module")
def rows():
    return ml_ops.run(__import__("pathlib").Path("/tmp/bzt-ml-ops-test"))


def _by(rows, experiment, **match):
    return [r for r in rows
            if r["experiment"] == experiment and all(r.get(k) == v for k, v in match.items())]


def test_dot_sweep_covers_every_length_and_both_strategies(rows):
    lengths = sorted({r["n"] for r in _by(rows, "dot")})
    assert lengths == list(ml_ops.DOT_LENGTHS)
    variants = {r["variant"] for r in _by(rows, "dot", format=ml_ops.Z)}
    assert {"exact accumulation", "per-step rounding"} <= variants


def test_exact_dot_is_never_worse_than_per_step_rounding(rows):
    for row in _by(rows, "dot", format=ml_ops.Z, variant="exact accumulation"):
        naive = _by(rows, "dot", format=ml_ops.Z, n=row["n"], variant="per-step rounding")
        if naive:
            assert row["rel_error"] <= naive[0]["rel_error"]


def test_exact_dot_error_stays_inside_the_zone_grid(rows):
    """z128's grid is 2^-22 relative; one rounding cannot do better than that and must not be worse."""
    for row in _by(rows, "dot", format=ml_ops.Z, variant="exact accumulation"):
        assert row["rel_error"] <= 2.0 ** -22


def test_float32_and_fp16_dot_carry_more_error_than_exact_z128(rows):
    for n in ml_ops.DOT_LENGTHS:
        exact = _by(rows, "dot", format=ml_ops.Z, n=n, variant="exact accumulation")[0]
        f32 = _by(rows, "dot", format="p24", n=n, variant="sequential float32")[0]
        half = _by(rows, "dot", format="fp16", n=n, variant="sequential fp16")[0]
        assert f32["rel_error"] > exact["rel_error"]
        assert half["rel_error"] > 100 * exact["rel_error"]


def test_matmul_exact_accumulation_beats_sequential_float32(rows):
    exact = _by(rows, "matmul", format=ml_ops.Z)[0]
    f32 = _by(rows, "matmul", format="p24")[0]
    assert exact["max_abs_error"] <= f32["max_abs_error"] * 4
    assert exact["max_rel_error"] < f32["max_rel_error"]


def test_softmax_overflow_is_detected_without_the_max_subtraction(rows):
    soft = _by(rows, "softmax")
    subtracted = [r for r in soft if r["variant"] == "max-subtracted"]
    unsubtracted = [r for r in soft if r["variant"] == "no max subtraction"]
    assert len(subtracted) == len(unsubtracted) == len(ml_ops.SOFTMAX_SCALES)
    assert all(r["nonfinite"] == 0 for r in subtracted)
    worst = unsubtracted[-1]                       # the largest scale
    assert worst["overflow"] == 1 and worst["nonfinite"] > 0


def test_accumulate_exact_keeps_the_increment_that_sequential_rounding_loses(rows):
    exact = _by(rows, "accumulate", format=ml_ops.Z, variant="exact accumulation")[0]
    naive = _by(rows, "accumulate", format=ml_ops.Z, variant="per-step rounding")[0]
    f32 = _by(rows, "accumulate", format="p24")[0]
    assert exact["lost_increment"] < naive["lost_increment"] < f32["lost_increment"]
    assert exact["lost_increment"] < 0.01, "exact accumulation should keep >99% of the increment"


def test_rows_are_csv_ready(rows):
    keys = {"experiment", "format", "n", "variant", "rel_error", "max_abs_error",
            "max_rel_error", "overflow", "nonfinite", "lost_increment"}
    for row in rows:
        assert set(row) <= keys
