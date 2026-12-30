"""Larger version of `tests/test_nearest_code.py`: how often is the ±2 search not nearest?

Writes one row per format with the number of values checked, the number of counterexamples, the
worst error ratio when one exists, and the wall time. A counterexample row keeps the code, the
value and both distances, so it can be reproduced without the search.
"""
from __future__ import annotations

import csv
import time
from pathlib import Path

import modules  # noqa: F401
from core import get
from tests.test_nearest_code import FORMATS, _samples, nearest_by_brute_force

from core.format import to_fraction


def run(out: Path, samples: int = 20000) -> list[dict]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in FORMATS:
        fmt = get(name)
        checked = counterexamples = 0
        worst_ratio, worst = 1.0, ""
        t0 = time.perf_counter()
        for x in _samples(fmt, samples):
            code = fmt.encode(x)
            got = abs(to_fraction(fmt.decode(code)) - x)
            want = nearest_by_brute_force(fmt, x)
            checked += 1
            if want is None or got <= want[0]:
                continue
            counterexamples += 1
            ratio = float(got / want[0]) if want[0] else float("inf")
            if ratio > worst_ratio:
                worst_ratio = ratio
                worst = (f"value={x} encoded={code:#010x} err={float(got):.3e} "
                         f"nearest={want[1]:#010x} err={float(want[0]):.3e}")
        rows.append({"format": name, "checked": checked, "counterexamples": counterexamples,
                     "worst_ratio": worst_ratio, "worst": worst,
                     "seconds": round(time.perf_counter() - t0, 2)})
    with (out / "nearest.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows
