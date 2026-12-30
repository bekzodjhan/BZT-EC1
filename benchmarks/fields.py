"""3-D fields at scale: the case where a block-transform compressor should win.

Every comparison so far used 400-600 element 1-D arrays, where ZFP pays for block headers and
A21H pays for nothing. Here the arrays are 3-D and up to 2^18 values, which is the shape ZFP is
built for. If A21H's compression story were an artefact of tiny 1-D arrays, this suite would show
it. `A21H + split` quantizes elementwise and then zlib-compresses the field streams; ZFP sees the
whole 3-D block structure.
"""
from __future__ import annotations

import csv
import math
from pathlib import Path

import modules  # noqa: F401
from compression import split, zfp
from core import get
from core.format import to_fraction

FIELDS = ("smooth", "gradient", "price_grid")
SHAPE = (48, 48, 48)          # 110,592 values: real 3-D blocks, still one core


def make_field(kind: str, shape: tuple[int, int, int] = SHAPE) -> list[float]:
    """A 3-D field in pure Python, so the suite runs in CI without numpy."""
    if kind not in FIELDS:
        raise ValueError(f"unknown field {kind!r}; known: {', '.join(FIELDS)}")
    n = shape[0]
    x = [2 * math.pi * i / (n - 1) for i in range(n)]
    out = []
    for i in range(n):
        for j in range(n):
            for k in range(n):
                xx, yy, zz = x[i], x[j], x[k]
                if kind == "smooth":
                    out.append(math.sin(xx) * math.cos(yy) + 0.5 * math.sin(2 * zz))
                elif kind == "gradient":
                    out.append(math.tanh(3 * math.sin(xx) * math.sin(yy)) + 0.1 * math.cos(5 * zz))
                else:
                    out.append(50 + 30 * math.sin(xx / 2) * math.cos(yy / 3) + 10 * math.sin(4 * zz))
    return out


def run(out: Path, shape: tuple[int, int, int] = SHAPE) -> list[dict]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for kind in FIELDS:
        values = make_field(kind, shape)
        for name in ("a21h14", "p24"):
            fmt = get(name)
            codes = [fmt.encode(v) for v in values]
            # the codec is lossless, so the *format's* quantization error is the row's error
            err = max(abs(fmt.decode(c) - to_fraction(v)) for c, v in zip(codes, values))
            r = split.encode(codes, layout=name)
            rows.append({"field": kind, "values": len(values), "method": f"{name}+split",
                         "bits_per_value": r.bits_per_value, "max_abs_error": float(err)})
        if zfp.available():
            acc = zfp.roundtrip(values, mode="accuracy")
            rows.append({"field": kind, "values": len(values), "method": "zfp@2^-20",
                         "bits_per_value": acc.bits_per_value,
                         "max_abs_error": acc.max_abs_error})
            for rate in ("rate16", "rate8"):
                r = zfp.roundtrip(values, mode=rate)
                rows.append({"field": kind, "values": len(values), "method": f"zfp@{rate[4:]}",
                             "bits_per_value": r.bits_per_value,
                             "max_abs_error": r.max_abs_error})
    with (out / "fields.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows
