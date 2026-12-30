"""Hunt for exact ties between the encoder's candidates and check the fast path agrees.

Random values never land on a tie (a midpoint is measure zero), so the tie-break rules — class
rank first, then payload parity — are only exercised by values built to be equidistant from two
codes. This walks the seams: BODY against each ring grid, the two ring grids against each other,
and the parity ties inside a grid. Every value is then asked two questions:

1. does the C fast path emit the same code as the Python reference encoder;
2. is that code canonical — nothing nearer, and on an exact tie the lowest class rank, then the
   even payload, then the smaller code.

Both are checked by evaluating a small local set of rival codes per class (the neighbours of the
seed the encoder would use), so the whole run stays O(values).

Usage: python3 -m benchmarks.tie_hunt [--csv results/tie_hunt.csv] [--per-grid N]
"""

from __future__ import annotations

import argparse
import csv
from fractions import Fraction

import modules  # noqa: F401  (registers the formats)
from core import get
from formats import _native

CLASS_SHIFT = 29
RING, BODY, UNIFORM = 0, 1, 2


def dyadic_to_float(fr: Fraction) -> float | None:
    """Exact Fraction -> float, or None when the value does not fit 53 bits."""
    n, d = fr.numerator, fr.denominator
    if d <= 0 or d & (d - 1):
        return None
    while n and n % 2 == 0:
        n //= 2
        d //= 2
    if n.bit_length() > 53:
        return None
    return float(fr)


def value_of(engine, code: int) -> Fraction:
    return engine.decode_frac(code)


def nearest_body(engine, a: Fraction) -> tuple[int, Fraction]:
    """Nearest BODY code to `a`, computed from the body grid instead of scanning it."""
    top = 1 << engine.M
    n = int(a)
    best = None
    for k in range(-4, 6):
        scale = Fraction(2) ** k
        m = round((a / scale - 1) * top)
        if not 0 <= m < top:
            continue
        ef = engine.bias + k
        code = (BODY << CLASS_SHIFT) | (ef << engine.M) | m
        v = scale * Fraction(top + m, top)
        err = abs(v - a)
        if best is None or err < best[1]:
            best = (code, err)
    assert best is not None
    return best[0], best[1]


def rivals(engine, a: Fraction) -> list[tuple[int, Fraction]]:
    """The codes that could plausibly beat the encoder's pick, with their exact errors."""
    out: list[tuple[int, Fraction]] = []
    top = 1 << engine.F
    n = int(a)
    u = a - n
    for nn in (n, n + 1):
        for frac_u in (u, 1 - u):
            if not 0 <= frac_u < 1:
                continue
            seeds = {0, top - 1}          # u = 0 and the deepest point of the upper half
            if 0 < frac_u < 1:
                seeds.add(engine.hull.r_of_u(frac_u))
            if 0 < 1 - frac_u < 1:
                seeds.add(engine.hull.r_of_u(1 - frac_u))
            for base_r in seeds:
                for dr in (-2, -1, 0, 1, 2):
                    r = base_r + dr
                    if 0 <= r < top:
                        code = (RING << CLASS_SHIFT) | (nn << engine.F) | r
                        out.append((code, abs(value_of(engine, code) - a)))
            r0 = round(frac_u * top)
            for dr in (-2, -1, 0, 1, 2):
                r = r0 + dr
                if 0 <= r < top:
                    code = (UNIFORM << CLASS_SHIFT) | (nn << engine.F) | r
                    out.append((code, abs(value_of(engine, code) - a)))
    code, err = nearest_body(engine, a)
    out.append((code, err))
    for dm in (-1, 1):
        alt = code + dm
        out.append((alt, abs(value_of(engine, alt) - a)))
    return out


def rank(code: int) -> int:
    cls = (code >> CLASS_SHIFT) & 3
    return {RING: 0, BODY: 1, UNIFORM: 2}[cls]


def canonical_key(err: Fraction, code: int) -> tuple:
    return (err, rank(code), code & 1, code)


def build_values(engine, per_grid: int) -> list[tuple[str, float]]:
    top = 1 << engine.F
    step = max(1, top // per_grid)
    values: list[tuple[str, float]] = []

    for r in range(1, top - 1, step):
        mid = (engine.hull.u_of_r(r) + engine.hull.u_of_r(r + 1)) / 2
        x = dyadic_to_float(mid)
        if x is not None and 0.0 <= x < 1.0:
            values.append(("hull-midpoint", 1.0 + x))
    for r in range(0, top - 1, step):
        x = dyadic_to_float(Fraction(2 * r + 1, 2 * top))
        if x is not None and 0.0 <= x < 1.0:
            values.append(("uniform-midpoint", 1.0 + x))

    for r in range(1, top, step):
        vh = Fraction(1) + engine.hull.u_of_r(r)
        code_b, _err = nearest_body(engine, vh)
        x = dyadic_to_float((vh + value_of(engine, code_b)) / 2)
        if x is not None:
            values.append(("hull-vs-body", x))

    for r in range(0, top, step):
        vu = Fraction(1) + Fraction(r, top)
        code_b, _err = nearest_body(engine, vu)
        x = dyadic_to_float((vu + value_of(engine, code_b)) / 2)
        if x is not None:
            values.append(("uniform-vs-body", x))

    for r in range(1, top, step):
        vh = Fraction(1) + engine.hull.u_of_r(r)
        ru = min(max(round((vh - 1) * top), 0), top - 1)
        x = dyadic_to_float((vh + Fraction(1) + Fraction(ru, top)) / 2)
        if x is not None:
            values.append(("hull-vs-uniform", x))

    return values


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", default="results/tie_hunt.csv")
    ap.add_argument("--per-grid", type=int, default=400)
    args = ap.parse_args()

    fmt = get("a21h14")
    engine = fmt.engine
    values = build_values(engine, args.per_grid)

    disagree = not_canonical = 0
    rows = []
    by_kind: dict[str, list[int]] = {}
    for kind, x in values:
        py = fmt.encode(x)
        c = _native.encode(x)
        same = py == c
        disagree += 0 if same else 1
        a = Fraction(x)
        best = min((canonical_key(err, code) for code, err in rivals(engine, a)))
        expected = best[3]
        canonical = py == expected
        not_canonical += 0 if canonical else 1
        by_kind.setdefault(kind, [0, 0, 0])
        by_kind[kind][0] += 1
        by_kind[kind][1] += 0 if same else 1
        by_kind[kind][2] += 0 if canonical else 1
        rows.append([kind, repr(x), f"0x{py:08X}", f"0x{c:08X}", f"0x{expected:08X}",
                     int(same), int(canonical)])

    with open(args.csv, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["kind", "value", "python", "c", "canonical_expected", "same", "canonical"])
        w.writerows(rows)

    print(f"{len(values)} tie-seeking values -> {args.csv}")
    for kind, (total, bad, noncanon) in sorted(by_kind.items()):
        print(f"  {kind:18s} {total:5d} values, {bad} disagreements, {noncanon} non-canonical")
    print(f"cross-implementation disagreements: {disagree}")
    print(f"non-canonical choices: {not_canonical}")
    return 1 if (disagree or not_canonical) else 0


if __name__ == "__main__":
    raise SystemExit(main())
