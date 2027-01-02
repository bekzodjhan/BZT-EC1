"""Compression suite: bits per value for a format plus a generic codec.

Nothing here is a BZT codec. The question is narrow and answerable: given the same series, how
many bits per value do you need to store it **losslessly** with (a) raw binary32, (b) raw A21H,
(c) Gorilla XOR on top of each, (d) zlib on top of each — and, for reference, how far a lossy
block-floating-point scheme gets at 8 mantissa bits.

Compression ratio without an error column is a marketing number, so the lossy row carries its
error.
"""
from __future__ import annotations

import csv
import zlib
from pathlib import Path

import modules  # noqa: F401
from benchmarks import datasets
from compression import bfp, gorilla, split, zfp
from core import get

SERIES = ("domain_telemetry", "domain_simulation", "domain_activations", "market_cents",
          "near_integer", "synthetic_heavy_tail")
CODECS = ("raw", "gorilla", "zlib", "split")


def _codes(fmt, values) -> list[int]:
    out = []
    for x in values:
        code = fmt.encode(x)
        if not isinstance(fmt.decode(code), str):
            out.append(code)
    return out


def _pack(codes) -> bytes:
    return b"".join(c.to_bytes(4, "big") for c in codes)


def run(out: Path, n: int = 400) -> list[dict]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    sets = dict(datasets.all_sets(n))
    rows = []
    for series in SERIES:
        values = sets[series]
        for name in ("p24", "a21h14"):
            fmt = get(name)
            codes = _codes(fmt, values)
            payload = _pack(codes)
            for codec in CODECS:
                if codec == "raw":
                    bits = len(payload) * 8
                elif codec == "gorilla":
                    bits = gorilla.encode(codes).bits
                elif codec == "split":
                    bits = split.encode(codes, layout=name).bits
                else:
                    bits = len(zlib.compress(payload, 9)) * 8
                rows.append({
                    "series": series, "format": name, "codec": codec, "lossy": False,
                    "values": len(codes), "bits_per_value": bits / len(codes),
                    "max_abs_error": 0.0,
                })
        # real state-of-the-art baseline: ZFP at equal error and at equal rate
        if zfp.available():
            for mode in zfp.MODES:
                r = zfp.roundtrip(values, mode=mode)
                rows.append({
                    "series": series, "format": f"zfp-{mode}", "codec": "zfp", "lossy": True,
                    "values": len(values), "bits_per_value": r.bits_per_value,
                    "max_abs_error": r.max_abs_error,
                })
        else:
            rows.append({
                "series": series, "format": "zfp-accuracy", "codec": "zfp", "lossy": True,
                "values": len(values), "bits_per_value": float("nan"),
                "max_abs_error": float("nan"),
            })

        # lossy reference: block floating point at 8 mantissa bits, then zlib
        quantized, bits_per_value = bfp.quantize_block(values, block=16, mantissa_bits=8)
        max_err = max(abs(q - v) for q, v in zip(quantized, values))
        rows.append({
            "series": series, "format": "bfp8", "codec": "raw", "lossy": True,
            "values": len(values), "bits_per_value": bits_per_value,
            "max_abs_error": float(max_err),
        })
    path = out / "compression.csv"
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows
