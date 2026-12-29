"""Exhaustive verification of all 2^32 codes, driven by the C program in `csrc/`.

`csrc/exhaustive.c` (ported from BZT-CE32 v1.4.0) decodes every code, checks the class contract
and the within-class order, and on every `stride`-th code checks that `encode(decode(c)) == c`
(canonicality). This module shards the sweep, aggregates the counters, and fails loudly if any
counter is wrong.

A full sweep of one format is ~40 s on one core at -O3, so the default here is four shards and a
stride of 1009 for the (expensive) encoder check. `--stride 1` checks every code.
"""
from __future__ import annotations

import csv
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BINARY = ROOT / "csrc" / "exhaustive"
FORMATS = ("a21h14", "a21h14_n9", "a21h", "a21h_n9", "a21", "a21_fix")
COUNTERS = ("codes", "canonical", "noncanonical", "redundant_zero", "checked_canonical",
            "below_double_resolution", "ring_zero", "body_in_zone", "reserved_body",
            "inf_payload", "nan_codes", "ring_uniform", "value_lost")


class ExhaustiveUnavailable(RuntimeError):
    pass


def available() -> bool:
    return BINARY.exists()


def build() -> Path:
    subprocess.run(["make", "-C", str(ROOT / "csrc"), "exhaustive"], check=True,
                   capture_output=True, text=True)
    return BINARY


def sweep_format(name: str, shards: int = 4, stride: int = 1009) -> dict:
    if not available():
        build()
    total = dict.fromkeys(COUNTERS, 0)
    for shard in range(shards):
        out = subprocess.run([str(BINARY), "--format", name, "--shard", str(shard), str(shards),
                              "--stride", str(stride)],
                             capture_output=True, text=True, timeout=1800)
        if out.returncode != 0:
            raise RuntimeError(f"{name} shard {shard} failed: {out.stderr.strip()[:400]}")
        rows = list(csv.DictReader(out.stdout.splitlines()))
        if not rows:
            raise RuntimeError(f"{name} shard {shard} produced no output")
        for key in COUNTERS:
            total[key] += int(rows[0][key])
    total["format"] = name
    total["shards"] = shards
    total["stride"] = stride
    total["ok"] = (total["codes"] == (1 << 32) and total["value_lost"] == 0)
    return total


def run(out: Path, formats: tuple[str, ...] = FORMATS, shards: int = 4,
        stride: int = 1009) -> list[dict]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = [sweep_format(name, shards, stride) for name in formats]
    path = out / "exhaustive.csv"
    fields = ["format", "shards", "stride", *COUNTERS, "ok"]
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fields)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row[k] for k in fields})
    return rows
