"""Quantizer suite: A21H against the formats ML actually uses.

The comparison is deliberately asymmetric and says so: int8/int4/fp8/fp4/fp16/bf16 are
**fitted** on each dataset (`fit`), while A21H is not fitted at all — it has no calibration step
by construction. That asymmetry is the finding, not a flaw in the measurement: a format that
needs no calibration is worth something, but only if its error is competitive.
"""
from __future__ import annotations

import csv
from pathlib import Path

import modules  # noqa: F401
from ai_precision import QUANTIZERS, get_quantizer
from benchmarks import datasets, protocol
from core import BztError, get

FORMATS = ("p24", "a21h14", "z4", "z16", "z64", "z128", "q1616", "posit32")
QUANTS = ("int8", "int4", "int8_block32", "int4_block32", "fp16", "bf16", "fp8_e4m3", "fp4_e2m1")


def _format_report(fmt, values) -> dict:
    abs_err, rel_err = [], []
    for x in values:
        try:
            got = fmt.decode(fmt.encode(x))
        except BztError:
            continue
        if isinstance(got, str):
            continue
        abs_err.append(abs(got - x))
        if x != 0:
            rel_err.append(abs(got - x) / abs(x))
    a = sorted(float(e) for e in abs_err)
    r = sorted(float(e) for e in rel_err)
    return {
        "method": fmt.name, "kind": "format", "fitted": False,
        "bits_per_value": float(fmt.info.bits),
        "max_abs": a[-1] if a else float("nan"),
        "median_abs": a[len(a) // 2] if a else float("nan"),
        "max_rel": r[-1] if r else float("nan"),
        "median_rel": r[len(r) // 2] if r else float("nan"),
    }


def run(out: Path, n: int = 400) -> list[dict]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for set_name, values in datasets.all_sets(n):
        for name in FORMATS:
            rows.append({"dataset": set_name, **_format_report(get(name), values)})
        for name in QUANTS:
            q = get_quantizer(name).fit(values)
            rep = q.report(values)
            rows.append({"dataset": set_name, "method": name, "kind": "quantizer", "fitted": True,
                         **{k: rep[k] for k in ("bits_per_value", "max_abs", "median_abs",
                                                "max_rel", "median_rel")}})
    path = out / "quant.csv"
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows
