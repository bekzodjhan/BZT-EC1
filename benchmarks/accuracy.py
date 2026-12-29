"""Accuracy suite: exact absolute and relative error against a rational reference."""
from __future__ import annotations

import csv
from pathlib import Path

import modules  # noqa: F401  (registers the formats)
from benchmarks import datasets, protocol
from core import BztError, get, names, summarize

FORMATS = ("p24", "a21h14", "q1616", "posit32")


def measure(fmt, values) -> dict:
    abs_err, rel_err = [], []
    domain = special = 0
    for x in values:
        try:
            code = fmt.encode(x)
        except BztError:
            domain += 1
            continue
        got = fmt.decode(code)
        if isinstance(got, str):
            special += 1
            continue
        err = abs(got - x)
        abs_err.append(err)
        if x != 0:
            rel_err.append(err / abs(x))
    a, r = summarize(abs_err), summarize(rel_err)
    return {
        "n": len(values), "domain": domain, "special": special,
        "max_abs": a.get("max"), "mean_abs": a.get("mean"), "median_abs": a.get("median"),
        "max_rel": r.get("max"), "mean_rel": r.get("mean"),
        "p90_rel": r.get("p90"), "p99_rel": r.get("p99"), "p999_rel": r.get("p999"),
    }


def run(out: Path, n: int = 400) -> list[dict]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in FORMATS:
        fmt = get(name)
        for set_name, values in datasets.all_sets(n):
            row = {"dataset": set_name, "format": name, **measure(fmt, values)}
            rows.append(row)
    path = Path(out) / "accuracy.csv"
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    env = protocol.environment()
    with (Path(out) / "environment.txt").open("w") as fh:
        for k, v in env.items():
            fh.write(f"{k}: {v}\n")
    return rows
