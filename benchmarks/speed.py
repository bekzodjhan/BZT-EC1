"""Speed suite for the Python reference implementation.

These are *reference* timings: the pure-Python encoder does exact rational arithmetic, so the
numbers are 10-50x the C numbers published in BZT-CE32. They are here to compare formats
against each other under one implementation language, not to claim absolute speed.
"""
from __future__ import annotations

import csv
from pathlib import Path

import modules  # noqa: F401
from benchmarks import datasets, protocol
from core import BztError, get
from modules.compute import ExactSum

FORMATS = ("p24", "a21h14", "q1616", "posit32")
N_VALUES = 300
N_DOT = 2000


def _codes(fmt, values):
    out = []
    for x in values:
        try:
            code = fmt.encode(x)
        except BztError:
            continue
        if not isinstance(fmt.decode(code), str):
            out.append(code)
    return out


def run(out: Path) -> list[dict]:
    values = datasets.uniform_pm128(N_VALUES)
    dot_values = datasets.market_cents(N_DOT)
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for name in FORMATS:
        fmt = get(name)
        codes = _codes(fmt, values)
        if not codes:
            continue
        encode = protocol.time_repeats(lambda: [fmt.encode(x) for x in values])
        decode = protocol.time_repeats(lambda: [fmt.decode(c) for c in codes])
        exact = protocol.time_repeats(
            lambda: [ExactSum().add_code(fmt, c) for c in codes])
        dot_codes = _codes(fmt, dot_values)
        acc = ExactSum()
        for c in dot_codes:
            acc.add_product_codes(fmt, c, c)

        def run_dot():
            a = ExactSum()
            for c in dot_codes:
                a.add_product_codes(fmt, c, c)
            return a.value

        dot = protocol.time_repeats(run_dot)
        rows.append({
            "format": name,
            "values": len(values),
            "codes": len(codes),
            "encode_ns": protocol.ns_per_op(encode, len(values))["median"],
            "encode_iqr": protocol.ns_per_op(encode, len(values))["iqr"],
            "decode_ns": protocol.ns_per_op(decode, len(codes))["median"],
            "decode_iqr": protocol.ns_per_op(decode, len(codes))["iqr"],
            "exact_add_ns": protocol.ns_per_op(exact, len(codes))["median"],
            "dot_ns": protocol.ns_per_op(dot, len(dot_codes))["median"],
        })
    path = Path(out) / "speed.csv"
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows
