"""Accuracy suite: exact absolute, relative, RMSE, ULP and norm error, per dataset and format.

Every error is computed on `Fraction`; floats appear only in the summary. A promised bound is
checked by counting violations, because a bound that is exceeded is not a bound.
"""
from __future__ import annotations

import csv
import time
import tracemalloc
from pathlib import Path

import modules  # noqa: F401
from benchmarks import datasets, protocol
from core import BztError, get, summarize
from core.format import to_fraction
from core.metrics import bound_violations, norm_error, ulp_error

FORMATS = ("p24", "a21h14", "a22", "a23", "z4", "z16", "z64", "z128", "q1616", "posit32")
BOUND = to_fraction(1) / (1 << 20)          # the promise we check: 2^-20 absolute
LATENCY_SAMPLE = 120


def measure(fmt, values) -> dict:
    abs_err, rel_err, ulp_err = [], [], []
    decoded, reference = [], []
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
        decoded.append(got)
        reference.append(x)
        if x != 0:
            rel_err.append(err / abs(x))
        u = ulp_error(fmt, x, code)
        if u is not None:
            ulp_err.append(u)
    a, r, u = summarize(abs_err), summarize(rel_err), summarize(ulp_err)
    norm = norm_error(reference, decoded) if reference else {"rel_l2": float("nan")}

    sample = values[:LATENCY_SAMPLE]
    latencies = []
    for _ in range(3):
        for x in sample:
            t0 = time.perf_counter()
            try:
                fmt.encode(x)
            except BztError:
                continue
            latencies.append((time.perf_counter() - t0) * 1e9)
    latencies.sort()
    pct = (lambda p: latencies[min(len(latencies) - 1, int(len(latencies) * p))]) if latencies else (lambda p: float("nan"))

    return {
        "n": len(values), "domain": domain, "special": special,
        "max_abs": a.get("max"), "mean_abs": a.get("mean"), "median_abs": a.get("median"),
        "rmse_abs": a.get("rmse"),
        "max_rel": r.get("max"), "mean_rel": r.get("mean"),
        "p90_rel": r.get("p90"), "p99_rel": r.get("p99"), "p999_rel": r.get("p999"),
        "max_ulp": u.get("max"), "median_ulp": u.get("median"),
        "rel_l2": norm["rel_l2"],
        "violations_2^-20": bound_violations(abs_err, BOUND),
        "encode_p50_ns": pct(0.50), "encode_p95_ns": pct(0.95), "encode_p99_ns": pct(0.99),
    }


def run(out: Path, n: int = 400) -> list[dict]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    tracemalloc.start()
    rows = []
    for set_name, values in datasets.all_sets(n):
        csum = datasets.checksum(values)
        for name in FORMATS:
            row = {"dataset": set_name, "format": name, "checksum": csum,
                   **measure(get(name), values)}
            rows.append(row)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    path = out / "accuracy.csv"
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    env = protocol.environment()
    env["peak_ram_kb"] = str(peak // 1024)
    with (out / "environment.txt").open("w") as fh:
        for k, v in env.items():
            fh.write(f"{k}: {v}\n")
    return rows
