"""Persist the sum/dot vs mul+add accuracy ratio that three documents quote as 63x.

The number used to exist only inside a test assertion whose threshold was 20x, while
README, FORMAT_SPEC and KNOWN_LIMITATIONS all state 63x. A claim held by no artifact
and asserted at a third of its value is the shape of claim this repository is trying
to stop making, so the measurement is written down here and the test now asserts the
measured ratio rather than a loose bound.

Deterministic: seed 77, 2,000 steps, lead 1.0e3, products gauss(0,1)*gauss(0,0.02).
"""
from __future__ import annotations

import csv
import pathlib
import random
from fractions import Fraction

import modules  # noqa: F401  (registers the formats)
from core import get

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "results" / "fma_accumulation.csv"
MEMBERS = ("z4", "z16", "z64", "z128")
STEPS = 2000
SEED = 77


def measure(name: str) -> dict:
    fmt = get(name)
    rng = random.Random(SEED)
    lead = fmt.encode(1.0e3)
    pairs = [(fmt.encode(rng.gauss(0, 1)), fmt.encode(rng.gauss(0, 0.02)))
             for _ in range(STEPS)]

    exact = Fraction(1.0e3)
    for ca, cb in pairs:
        exact += Fraction(fmt.decode(ca)) * Fraction(fmt.decode(cb))

    two_step = lead
    for ca, cb in pairs:
        two_step = fmt.add(fmt.mul(ca, cb), two_step)
    once = fmt.sum([lead] + [fmt.mul(ca, cb) for ca, cb in pairs])

    err_two = abs(Fraction(fmt.to_float(two_step)) - exact)
    err_once = abs(Fraction(fmt.to_float(once)) - exact)
    return {"format": name, "steps": STEPS, "seed": SEED,
            "error_mul_add": float(err_two), "error_sum_dot": float(err_once),
            "ratio": float(err_two / err_once) if err_once else float("inf")}


def main() -> int:
    rows = [measure(m) for m in MEMBERS]
    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(f"{r['format']:<6}{r['error_mul_add']:.4e}  {r['error_sum_dot']:.4e}  {r['ratio']:.1f}x")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
