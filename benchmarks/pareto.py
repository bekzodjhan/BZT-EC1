"""Pareto front over (error, bits, speed) from the measured CSVs.

A point is dominated when another point is no worse on every axis and strictly better on one.
Only measured axes are used: energy is *not* an axis here because no energy meter was available
(`docs/KNOWN_LIMITATIONS.md`).
"""
from __future__ import annotations

import csv
from pathlib import Path


def load(out: Path) -> list[dict]:
    out = Path(out)
    points = []
    acc = list(csv.DictReader((out / "accuracy.csv").open()))
    speed = {(r["format"], r["path"]): r for r in csv.DictReader((out / "speed.csv").open())}
    for row in acc:
        fmt = row["format"]
        py = speed.get((fmt, "python"))
        native = speed.get((fmt, "native"))
        encode_ns = float(native["encode_ns"]) if native and native["encode_ns"] not in ("", "nan")             else (float(py["encode_ns"]) if py else float("nan"))
        points.append({
            "dataset": row["dataset"],
            "method": fmt,
            "max_abs": float(row["max_abs"]),
            "max_rel": float(row["max_rel"]),
            "bits": 32.0,
            "encode_ns": encode_ns,
        })
    return points


def pareto(points: list[dict], axes=("max_rel", "encode_ns")) -> list[dict]:
    """Non-dominated points on `axes` (lower is better for all of them)."""
    front = []
    for p in points:
        dominated = False
        for q in points:
            if q is p:
                continue
            if all(q[a] <= p[a] for a in axes) and any(q[a] < p[a] for a in axes):
                dominated = True
                break
        if not dominated:
            front.append(p)
    return front


def run(out: Path) -> list[dict]:
    points = load(out)
    rows = []
    by_dataset: dict[str, list[dict]] = {}
    for p in points:
        by_dataset.setdefault(p["dataset"], []).append(p)
    for dataset, group in by_dataset.items():
        for p in pareto(group):
            rows.append({**p, "pareto_axes": "max_rel,encode_ns"})
    path = Path(out) / "pareto.csv"
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows
