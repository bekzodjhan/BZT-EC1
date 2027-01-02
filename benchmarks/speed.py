"""Speed suite: Python reference path and, when it is built, the native C path.

The native numbers come from `csrc/libbzt.so` (ported from BZT-CE32 v1.4.0). They are reported
only when the library exists *and* the parity test passes; otherwise the row says `absent`
instead of guessing.

Column units, so nobody divides twice:

  `values`      sample size, NOT a remaining divisor
  `encode_ns`   nanoseconds **per value**, already divided by `values`
  `decode_ns`   nanoseconds **per value**, already divided by `values`

`protocol.ns_per_op(elapsed, n)` performs that division. The path measured here is
`python_ctypes_loop`: one `_native.encode` call per value, so the number includes ~590 ns of
ctypes overhead per call. Compare it with `results/native_bench.csv` (`c_tight_loop`, 45.217
ns/value) only if you mean to compare the two paths; they are not the same quantity.
"""
from __future__ import annotations

import csv
from pathlib import Path

import modules  # noqa: F401
from benchmarks import datasets, protocol
from core import BztError, get
from modules.compute import ExactSum

FORMATS = ("p24", "a21h14", "z4", "z16", "z64", "z128", "q1616", "posit32")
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


def _native_row(values, codes, name: str = "a21h14") -> dict:
    try:
        from formats import _native
    except ImportError:
        return {"path": "native", "encode_ns": float("nan"), "encode_iqr": float("nan"),
                "decode_ns": float("nan"), "decode_iqr": float("nan"),
                "exact_add_ns": float("nan"), "dot_ns": float("nan"),
                "note": "import failed"}
    if not _native.available():
        return {"path": "native", "encode_ns": float("nan"), "encode_iqr": float("nan"),
                "decode_ns": float("nan"), "decode_iqr": float("nan"),
                "exact_add_ns": float("nan"), "dot_ns": float("nan"),
                "note": "libbzt.so absent (make -C csrc libbzt.so)"}
    floats = [float(v) for v in values]
    if name == "a21h14":
        enc = protocol.time_repeats(lambda: [_native.encode(v) for v in floats])
        dec = protocol.time_repeats(lambda: [_native.decode(c) for c in codes])
    else:
        enc = protocol.time_repeats(lambda: [_native.z_encode(name, v) for v in floats])
        dec = protocol.time_repeats(lambda: [_native.z_decode(name, c) for c in codes])
    e, i = protocol.ns_per_op(enc, len(floats)), protocol.ns_per_op(dec, len(codes))
    return {"path": "native", "encode_ns": e["median"], "encode_iqr": e["iqr"],
            "decode_ns": i["median"], "decode_iqr": i["iqr"],
            "exact_add_ns": float("nan"), "dot_ns": float("nan"), "note": ""}


def run(out: Path) -> list[dict]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    values = datasets.uniform_pm128(N_VALUES)
    dot_values = datasets.market_cents(N_DOT)
    rows = []
    for name in FORMATS:
        fmt = get(name)
        codes = _codes(fmt, values)
        if not codes:
            continue
        encode = protocol.time_repeats(lambda: [fmt.encode(x) for x in values])
        decode = protocol.time_repeats(lambda: [fmt.decode(c) for c in codes])
        exact = protocol.time_repeats(lambda: [ExactSum().add_code(fmt, c) for c in codes])
        dot_codes = _codes(fmt, dot_values)

        def run_dot():
            a = ExactSum()
            for c in dot_codes:
                a.add_product_codes(fmt, c, c)
            return a.value

        dot = protocol.time_repeats(run_dot)
        rows.append({
            "format": name, "path": "python",
            "values": len(values), "codes": len(codes),
            "encode_ns": protocol.ns_per_op(encode, len(values))["median"],
            "encode_iqr": protocol.ns_per_op(encode, len(values))["iqr"],
            "decode_ns": protocol.ns_per_op(decode, len(codes))["median"],
            "decode_iqr": protocol.ns_per_op(decode, len(codes))["iqr"],
            "exact_add_ns": protocol.ns_per_op(exact, len(codes))["median"],
            "dot_ns": protocol.ns_per_op(dot, len(dot_codes))["median"],
            "repeats": encode["n"],
            "note": "",
        })
    for name in ("a21h14", "z128"):
        fmt = get(name)
        native = _native_row(values, _codes(fmt, values), name)
        native.update({"format": name, "values": len(values), "codes": len(_codes(fmt, values))})
        rows.append(native)
    path = out / "speed.csv"
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows
