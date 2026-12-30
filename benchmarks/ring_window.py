"""How far is the encoder's seed from the true nearest ring index?

`_ring_candidates` does not search the whole ring: it takes a seed `r_of_u(u)` and looks at
`r0 - 2 .. r0 + 2` in cells `n` and `n + 1`. That is a heuristic unless the distance is bounded.
This script measures the distance, exactly and over the whole fraction space.

Translation invariance makes the measurement complete for one grid. Inside the zone a value is
`n + u` and `|(n + u(r)) - (n + u_x)| = |u(r) - u_x|`, so the nearest ring *index* for a given
fraction `u_x` does not depend on the cell `n`: one cell covers all of them.

Both maps are re-derived in exact integers (`u = U / 2^P` over a common denominator, so every
comparison is an integer comparison) because the `Fraction` version costs ~200 us per point and the
scan has 3 * 2^F points per grid. The integer maps are checked against the engine's own `u_of_r`
and `r_of_u` on `VERIFY` samples before the scan starts, so a wrong re-derivation cannot pass
silently.

`results/ring_window.csv` reports, per format and grid, the worst `|r* - r0|` and any point where
that distance exceeds the ±2 window. Exceeding it is a real encoder bug: the nearest code would lie
outside the search and the encoder would return a worse value.
"""
from __future__ import annotations

import csv
import random
import sys
from fractions import Fraction
from pathlib import Path

import modules  # noqa: F401
from core import get

OUT = Path(__file__).resolve().parents[1] / "results" / "ring_window.csv"
VERIFY = 2000
# interior points of each Voronoi cell, as fractions of the gap to the next code
FRACTIONS = ((1, 4), (1, 2), (3, 4))


def _scaled_hull(F: int, hull_s: int):
    """(P, U(r), r_of_u(U)) for the hull grid, every value an integer over 2^P."""
    K = F - 1
    m2 = K - hull_s
    g_max = (1 << hull_s) - 1
    P = g_max + 2 + m2
    L = 1 << P
    full = (1 << K) - 1

    def U(r: int) -> int:
        if r == 0:
            return 0
        side = r >> K
        j = r & full
        if side:
            j = full - j
        g = g_max - (j >> m2)
        m = j & ((1 << m2) - 1)
        d = ((1 << m2) | m) << (g_max - g)
        return L - d if side else d

    def r_of_u(u: int) -> int:
        """The engine's seed, mirrored exactly: same branches, same round-half-even."""
        if u == 0:
            return 0
        side = 1 if u > (L >> 1) else 0
        d = L - u if side else u
        if 2 * d >= L:
            g, m = 0, (1 << m2) - 1
        else:
            g = -(d.bit_length() - 1 - P) - 2                 # -floor(log2(d/L)) - 2
            if g < 0:
                g, m = 0, (1 << m2) - 1
            elif g > g_max:
                g, m = g_max, 0
            else:
                t = (d << (g + 2)) - L                        # (d/L * 2^(g+2) - 1), scaled by L
                num = t << m2
                q, rem = divmod(num, L)
                if 2 * rem > L or (2 * rem == L and q & 1):
                    q += 1
                m = q
                if m >= (1 << m2):
                    m = 0
                    g -= 1
                    if g < 0:
                        g, m = 0, (1 << m2) - 1
        j = ((g_max - g) << m2) | m
        if side:
            j = full - j
        return (side << K) | j

    return P, U, r_of_u


def _scaled_fix(F: int):
    P = F
    L = 1 << F

    def U(r: int) -> int:
        return r

    def r_of_u(u: int) -> int:
        return min(max(u, 0), L - 1)

    return P, U, r_of_u


def _check(fmt, grid, U, r_of_u, P: int, rng: random.Random) -> None:
    """The integer maps must agree with the engine before they are trusted."""
    for _ in range(VERIFY):
        r = rng.randrange(1 << grid.F)
        if int(grid.u_of_r(r) * (1 << P)) != U(r):
            raise SystemExit(f"{fmt.name}: U(r) disagrees with u_of_r at r={r}")
        u = rng.randrange(1 << P)
        want = grid.r_of_u(Fraction(u, 1 << P))
        got = r_of_u(u)
        if want != got:
            raise SystemExit(f"{fmt.name}: r_of_u disagrees at u={u}/2^{P} "
                             f"(engine {want}, integer {got})")


def scan(U, r_of_u, top: int):
    worst = 0
    violations = []
    prev_r = prev_u = None
    for r in range(top):
        u = U(r)
        if prev_r is not None:
            gap = u - prev_u
            if gap > 0:
                for num, den in FRACTIONS:
                    x = prev_u + gap * num // den
                    seed = r_of_u(x)
                    nearest = prev_r if (x - prev_u) < (u - x) else r
                    offset = abs(nearest - seed)
                    if offset > worst:
                        worst = offset
                    if offset > 2 and len(violations) < 8:
                        violations.append((prev_r, r, x, seed, nearest, offset))
        prev_r, prev_u = r, u
    return worst, violations


DEFAULT_FORMATS = ("a21h14", "a21h14_n9", "a21h1h", "a21h1u")


def run(formats=DEFAULT_FORMATS, limit=None, out: Path | None = None) -> Path:
    rows = []
    rng = random.Random("window")
    for name in formats:
        fmt = get(name)
        engine = getattr(fmt, "engine", None)
        if engine is None:                                   # one-class-bit family: one grid
            grid = fmt.grid
            make = _scaled_fix if grid.grid == "fix" else _scaled_hull
            args = (grid.F,) if grid.grid == "fix" else (grid.F, grid.hull_s)
            grids = [(grid.grid, grid, make(*args))]
        else:
            grids = [("hull", engine.hull, _scaled_hull(engine.hull.F, engine.hull.hull_s))]
            if getattr(engine, "uniform", None) is not None:
                grids.append(("uniform", engine.uniform, _scaled_fix(engine.uniform.F)))
        for grid_name, grid, (P, U, r_of_u) in grids:
            _check(fmt, grid, U, r_of_u, P, rng)
            top = 1 << grid.F
            if limit:
                top = min(top, limit)
            worst, violations = scan(U, r_of_u, top)
            rows.append({
                "format": name, "grid": grid_name, "codes": top,
                "worst_offset": worst, "violations": len(violations),
                "detail": "; ".join(f"r={a}..{b} u={u}/2^{P} seed={s} nearest={n} off={o}"
                                    for a, b, u, s, n, o in violations),
            })
            print(f"{name}/{grid_name}: {top} codes, worst |r*-r0| = {worst}, "
                  f"violations = {len(violations)}", flush=True)
    path = Path(out) if out is not None else OUT
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return path


if __name__ == "__main__":
    argv = sys.argv[1:]
    limit = None
    if "--limit" in argv:
        i = argv.index("--limit")
        limit = int(argv[i + 1])
        del argv[i:i + 2]
    run(tuple(a for a in argv if not a.startswith("-")) or DEFAULT_FORMATS, limit)
