"""Does the second class bit pay for itself? (O2 in BZT_RESEARCH_OPPORTUNITIES)

`a21h14` spends two class bits (BODY / hull / uniform / NaN) and keeps a 21-bit significand.
`a21h1h` and `a21h1u` spend one class bit, keep 22 significand bits, and get one ring grid each.
This suite measures all four formats (plus binary32) on the same data so the trade is visible:

* BODY-dominated data: the 1-bit variants should win by one significand bit (2x).
* in-zone data: the 2-bit format has two grids to choose from, so it can win locally.
"""
from __future__ import annotations

import csv
from pathlib import Path

import modules  # noqa: F401
from benchmarks import datasets
from core import get
from core.format import to_fraction
from core.metrics import ulp_error

FORMATS = ("a21h14", "a21h1h", "a21h1u", "p24")
SETS = ("market_cents", "near_integer", "domain_telemetry", "domain_simulation",
        "synthetic_uniform_pm128", "adversarial")


def _row(fmt, values, set_name: str) -> dict:
    abs_err, rel_err, ulp_err = [], [], []
    for x in values:
        x = to_fraction(x)
        back = fmt.decode(fmt.encode(x))
        if isinstance(back, str):
            continue
        err = abs(back - x)
        abs_err.append(err)
        if x != 0:
            rel_err.append(err / abs(x))
        u = ulp_error(fmt, x)
        if u is not None:
            ulp_err.append(u)
    a, r, u = sorted(abs_err), sorted(rel_err), sorted(ulp_err)
    return {
        "dataset": set_name,
        "format": fmt.name,
        "class_bits": 2 if fmt.name.startswith("a21h14") else (1 if fmt.name.startswith("a21h1") else 0),
        "significand_bits": fmt.capabilities().get("significand_bits", 24),
        "max_abs": float(a[-1]) if a else float("nan"),
        "median_abs": float(a[len(a) // 2]) if a else float("nan"),
        "max_rel": float(r[-1]) if r else float("nan"),
        "max_ulp": float(u[-1]) if u else float("nan"),
        "violations_2^-20": sum(1 for e in abs_err if e > to_fraction(1) / (1 << 20)),
    }


def run(out: Path, n: int = 400) -> list[dict]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    sets = dict(datasets.all_sets(n))
    rows = [_row(get(name), sets[set_name], set_name) for set_name in SETS for name in FORMATS]
    with (out / "class_bits.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows
