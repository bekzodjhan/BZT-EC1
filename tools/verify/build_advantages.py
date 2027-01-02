#!/usr/bin/env python3
"""Derive results/advantages.csv from the raw results.

Every advantage ratio in the documentation is computed here, from files that
already exist in results/, so the claim manifest can point at a single table
instead of asking a reader to divide two files by hand.

Run from the repository root:

    python3 tools/verify/build_advantages.py
"""
from __future__ import annotations

import csv
import pathlib

ROOT = pathlib.Path(__file__).resolve().parents[2]


def accuracy() -> dict[tuple[str, str], dict[str, str]]:
    rows = list(csv.DictReader((ROOT / "results/accuracy.csv").open()))
    return {(r["dataset"], r["format"]): r for r in rows}


def compression() -> dict[tuple[str, str, str], float]:
    out = {}
    for r in csv.DictReader((ROOT / "results/compression.csv").open()):
        try:
            out[(r["series"], r["format"], r["codec"])] = float(r["bits_per_value"])
        except (KeyError, ValueError):
            continue
    return out


def exact_accum() -> dict[str, dict[str, float]]:
    """Parse the fixed-width table in results/exact_accum_parity.txt."""
    out: dict[str, dict[str, float]] = {}
    src = ROOT / "results/exact_accum_parity.txt"
    if not src.exists():
        return out
    for line in src.read_text().splitlines():
        parts = line.split()
        if len(parts) == 4:
            try:
                out[parts[0]] = {"naive": float(parts[2]), "exact": float(parts[3])}
            except ValueError:
                pass
    return out


def speed(path: pathlib.Path, key: str, name: str) -> float:
    for r in csv.DictReader(path.open()):
        if r.get("format") == name or r.get("path") == name:
            return float(r[key])
    raise LookupError(f"{name} not in {path.name}")


def main() -> int:
    acc = accuracy()
    comp = compression()
    exact = exact_accum()

    rows: list[dict[str, str]] = []

    def ratio(name: str, direction: str, num: float, den: float, formula: str) -> None:
        rows.append({
            "metric": name,
            "direction": direction,
            "numerator": f"{num:.10g}",
            "denominator": f"{den:.10g}",
            "ratio": f"{num / den:.6f}",
            "formula": formula,
        })

    for dataset in ("synthetic_uniform_pm128", "market_cents", "near_integer",
                    "synthetic_uniform_pm1", "synthetic_normal"):
        a, b = acc[(dataset, "p24")], acc[(dataset, "a21h14")]
        ratio(f"max_abs__{dataset}", "greater means a21h14 is more accurate",
              float(a["max_abs"]), float(b["max_abs"]),
              "p24.max_abs / a21h14.max_abs")

    for dataset in ("market_cents", "synthetic_uniform_pm128"):
        a, b = acc[(dataset, "p24")], acc[(dataset, "a21h14")]
        ratio(f"mean_abs__{dataset}", "greater means a21h14 is more accurate",
              float(a["mean_abs"]), float(b["mean_abs"]),
              "p24.mean_abs / a21h14.mean_abs")

    if exact:
        a = exact["a21h14"]
        ratio("exact_accum__a21h14", "greater means quire accumulation helps more",
              a["naive"], a["exact"], "naive_relerr / exact_relerr")

    num = comp.get(("market_cents", "p24", "split"))
    den = comp.get(("market_cents", "a21h14", "split"))
    if num and den:
        ratio("compression__market_cents", "less than 1 means a21h14 spends more bits",
              num, den, "p24.bits_per_value / a21h14.bits_per_value")

    bench = ROOT / "results/native_bench.csv"
    fair = ROOT / "results/speed_fair.csv"
    if bench.exists() and fair.exists():
        slow = speed(bench, "ns_per_value", "a21h14")
        fast = speed(fair, "ns_per_op", "float32")
        ratio("encode_speed__vs_float32", "less than 1 means a21h14 is slower",
              fast, slow, "float32.hardware_ns / a21h14.c_loop_ns")

    out = ROOT / "results/advantages.csv"
    with out.open("w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["metric", "direction", "numerator",
                                           "denominator", "ratio", "formula"])
        w.writeheader()
        w.writerows(rows)
    print(f"wrote {out.relative_to(ROOT)}: {len(rows)} rows")
    for r in rows:
        print(f"  {r['metric']:<34} {r['ratio']:>10}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
