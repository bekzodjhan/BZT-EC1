"""Verified numeric engines, ported from BZT-CE32-bit21-bit24 v1.4.0 (commit 4c8f8d4).

`reference.py`  exact helpers (Fraction <-> scaled integers, pow2, rounding)
`a21.py`        BZT-A21 geometry: BODY + two ring grids (hull / uniform)
`v14.py`        BZT-A21H v1.4: one meaning per code, +/-INF in BODY, `dyadic`
`posit.py`      posit32 es=2 reference, validated against published posit8/16 tables

These files are the *reference implementation*; the adapters in `modules/numeric/*.py`
put them behind the BZT-EC1 `Format` interface. Parity between the two paths is covered by
`tests/test_engine_parity.py`.
"""
from . import a21, posit, reference, v14  # noqa: F401

__all__ = ["a21", "posit", "reference", "v14"]
