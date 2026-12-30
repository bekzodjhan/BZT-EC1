"""Where does an adaptive format's error come from: the ring or the exponent?

`a21h14`, `a22` and `a23` are the same 2-class-bit family with a different split of the 29 payload
bits between the zone width `N` and the ring fraction `F` (BODY gets `E + M = 29`):

| format | E | M | N | F | ring zone | ring half-step |
|---|---|---|---|---|---|---|
| a21h14 | 8 | 21 | 7 | 22 | [1,128) | 2^-24 |
| a22 | 7 | 22 | 6 | 23 | [1,64) | 2^-25 |
| a23 | 6 | 23 | 5 | 24 | [1,32) | 2^-26 |

A wider significand is not free: it costs one zone bit, so within a *narrower* zone the ring is
finer, and outside it BODY is what it always was. This suite measures both halves separately, so the
trade-off is a number rather than a slogan. `results/zone_split.csv`.
"""
from __future__ import annotations

import csv
from fractions import Fraction
from pathlib import Path

import modules  # noqa: F401
from benchmarks import datasets
from core import get
from core.format import to_fraction

FORMATS = ("p24", "a21h14", "a22", "a23", "z4", "z128")
DATASETS = ("near_integer", "market_cents", "uniform_pm128")
LIMIT = 400


def zone_of(fmt) -> int | None:
    engine = getattr(fmt, "engine", None)
    n = getattr(engine, "N", None)
    return None if n is None else 1 << n


def run(out: Path) -> list[dict]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for dataset in DATASETS:
        values = getattr(datasets, dataset)(LIMIT)
        for name in FORMATS:
            fmt = get(name)
            zone = zone_of(fmt)
            inside: list[float] = []
            outside: list[float] = []
            for v in values:
                x = to_fraction(v)
                err = abs(fmt.decode(fmt.encode(v)) - x)
                if zone is None or abs(x) < zone:
                    inside.append(float(err))
                else:
                    outside.append(float(err))
            rows.append({
                "dataset": dataset, "format": name,
                "zone": "" if zone is None else zone,
                "n_in_zone": len(inside), "n_out": len(outside),
                "max_abs_in": max(inside) if inside else float("nan"),
                "median_abs_in": _median(inside),
                "max_abs_out": max(outside) if outside else float("nan"),
                "median_abs_out": _median(outside),
            })
    with (out / "zone_split.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def _median(xs: list[float]) -> float:
    if not xs:
        return float("nan")
    s = sorted(xs)
    mid = len(s) // 2
    return s[mid] if len(s) % 2 else (s[mid - 1] + s[mid]) / 2


if __name__ == "__main__":
    rows = run(Path(__file__).resolve().parents[1] / "results")
    for r in rows:
        print(r)
