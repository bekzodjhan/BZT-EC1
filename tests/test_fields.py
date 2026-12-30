"""The 3-D field suite must be deterministic and must measure real error on both sides."""
import math

import pytest

import modules  # noqa: F401
from benchmarks import fields
from compression import zfp


def test_fields_are_deterministic_and_finite():
    a = fields.make_field("smooth", (8, 8, 8))
    b = fields.make_field("smooth", (8, 8, 8))
    assert a == b
    assert all(math.isfinite(v) for v in a)


def test_price_field_sits_inside_the_zone():
    values = fields.make_field("price_grid", (8, 8, 8))
    assert all(1 <= abs(v) < 128 for v in values)


def test_unknown_field_is_refused():
    with pytest.raises(ValueError):
        fields.make_field("magic", (4, 4, 4))


def test_run_records_measured_error_for_every_method(tmp_path):
    rows = fields.run(tmp_path, shape=(8, 8, 8))
    assert rows
    for row in rows:
        assert row["bits_per_value"] > 0
        assert row["max_abs_error"] == row["max_abs_error"], row   # not NaN
        if row["method"].startswith("a21h14"):
            assert row["max_abs_error"] < 1e-6
