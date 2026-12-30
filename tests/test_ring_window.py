"""The ±2 ring window is measured, not assumed.

`benchmarks/ring_window.py` re-derives both ring maps in exact integers, checks the re-derivation
against the engine's own `u_of_r` / `r_of_u`, and then walks every Voronoi cell interior of one
representative cell per grid. Translation invariance (`|(n + u(r)) - (n + u_x)| = |u(r) - u_x|`)
makes one cell cover every `n`.

This test runs the same scan on a slice so a regression shows up in the suite in seconds; the full
run (23.6 million interior points) is `bzt-ec1 benchmark --suite ring-window`.
"""
from __future__ import annotations

import pytest

import modules  # noqa: F401
from benchmarks import ring_window

SLICE = 40_000
TOLERANCE = 2


@pytest.mark.parametrize("name", ("a21h14", "a21h1h"))
def test_window_contains_the_nearest_index(name, tmp_path):
    path = ring_window.run((name,), limit=SLICE, out=tmp_path / "window.csv")
    rows = [r for r in path.read_text().splitlines()[1:] if r]
    assert rows, "the scan produced no rows"
    for row in rows:
        cells = row.split(",")
        assert int(cells[3]) <= TOLERANCE, row


def test_integer_maps_match_the_engine():
    """`_check` raises if the integer re-derivation drifts, so reaching the scan means it matched."""
    from core import get

    fmt = get("a21h14")
    grid = fmt.engine.hull
    P, U, r_of_u = ring_window._scaled_hull(grid.F, grid.hull_s)
    import random

    ring_window._check(fmt, grid, U, r_of_u, P, random.Random(1))
