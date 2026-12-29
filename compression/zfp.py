"""ZFP 1.0.1 as a *real* state-of-the-art lossy baseline (optional dependency).

Why: the biggest hole in this repository's evidence was "we never compared against ZFP". ZFP is
the reference block-transform compressor for floating-point arrays, and `zfpy` exposes it in
fixed-accuracy and fixed-rate modes, which are exactly the two axes a numeric format competes on:

* equal **error**   -> `mode="accuracy"`, `tolerance=t`
* equal **bits**    -> `mode="rate"`, `rate=b`

`zfpy` is optional: without it every function here raises `ZfpUnavailable` and the benchmark writes
a row saying `absent` rather than guessing. SZ3, SPERR and MGARD are not installable in this
environment (`pip install sz3` -> "No matching distribution"), so they stay gaps, not numbers.
"""
from __future__ import annotations

from dataclasses import dataclass
from fractions import Fraction

from core.format import to_fraction

MODES = ("accuracy", "rate16", "rate8")


class ZfpUnavailable(RuntimeError):
    """zfpy (ZFP 1.0.1) is not installed."""


@dataclass
class Result:
    bits: int
    values: int
    max_abs_error: float
    max_rel_error: float

    @property
    def bits_per_value(self) -> float:
        return self.bits / self.values if self.values else float("nan")


def _zfpy():
    try:
        import zfpy  # noqa: PLC0415  (optional dependency, imported on use)
    except ImportError as exc:                      # pragma: no cover - depends on the machine
        raise ZfpUnavailable("pip install zfpy") from exc
    return zfpy


def available() -> bool:
    try:
        _zfpy()
    except ZfpUnavailable:
        return False
    return True


def version() -> str:
    return getattr(_zfpy(), "__version__", "unknown")


def roundtrip(values, mode: str = "accuracy", tolerance: float = 2.0 ** -20,
              rate: int = 16) -> Result:
    """Compress and decompress with ZFP, returning bits/value and the *measured* error."""
    import numpy as np

    zfpy = _zfpy()
    exact = [to_fraction(v) for v in values]
    array = np.array([float(v) for v in exact], dtype=np.float64)
    if mode == "accuracy":
        payload = zfpy.compress_numpy(array, tolerance=tolerance)
    elif mode.startswith("rate"):
        payload = zfpy.compress_numpy(array, rate=int(mode[4:]))
    else:
        raise ValueError(f"unknown ZFP mode {mode!r}; known: {MODES}")
    back = zfpy.decompress_numpy(payload)
    abs_err = [abs(Fraction(float(b)) - x) for b, x in zip(back, exact)]
    rel_err = [abs(Fraction(float(b)) - x) / abs(x) for b, x in zip(back, exact) if x != 0]
    return Result(len(payload) * 8, len(array),
                  float(max(abs_err)), float(max(rel_err)) if rel_err else float("nan"))
