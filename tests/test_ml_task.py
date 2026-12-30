"""The toy ML suite must stay deterministic and must keep a control that can fail."""
import pytest

pytest.importorskip("numpy")

import modules  # noqa: F401
from benchmarks import ml_task


def test_clusters_are_deterministic():
    x1, y1 = ml_task.clusters(64, seed=3)
    x2, y2 = ml_task.clusters(64, seed=3)
    assert (x1 == x2).all() and (y1 == y2).all()
    assert set(y1.tolist()) <= {0, 1, 2, 3}


def test_quantize_none_is_identity_and_bf16_coarsens():
    import numpy as np

    v = np.array([0.1, 1.0, -0.3])
    assert (ml_task.quantize(v, None) == v).all()
    coarse = ml_task.quantize(v, "bf16")
    assert float(np.abs(coarse - v).max()) > 0.0
    fine = ml_task.quantize(v, "a21h14")
    assert float(np.abs(fine - v).max()) < 1e-6


def test_summary_keeps_the_bf16_control():
    """The control exists to prove the harness can see a coarse format; keep it."""
    assert "bf16" in ml_task.FORMATS
    assert "fp16" in ml_task.FORMATS
