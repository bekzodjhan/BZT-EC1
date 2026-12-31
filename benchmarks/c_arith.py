"""The C arithmetic, measured: where the time goes and what a second implementation costs.

`tests/test_c_zarith.py` proves the C ops agree with the Python reference bit for bit. This suite
answers the other question — is that agreement affordable — and it keeps the two implementations
apart instead of pretending they are comparable:

    native   -- csrc/bench_zarith.c, real C, best of five repeats over 65,536 elements
    python   -- the Fraction reference through ctypes, which is what the tests compare against

The Python rows are not a performance claim about the format; they measure an interpreter plus
`Fraction`. They are here because "the native path is N times faster than the reference" is a
number the brief asks for, and because a 15x gap to a vectorised float32 dot is the honest price of
exact accumulation and belongs in the same table as the speed-ups.
"""
from __future__ import annotations

import csv
import platform
import subprocess
from pathlib import Path

import modules  # noqa: F401
from core import get

ROOT = Path(__file__).resolve().parents[1]
BENCH = ROOT / "csrc" / "bench_zarith"
N = 65_536
PY_N = 2_000          # the Fraction path is ~1000x slower, so it gets a smaller vector


def _build() -> Path:
    sources = ["bench_zarith.c", "zarith.c", "bzt.c", "bzt_fast.c", "zfamily.c"]
    cmd = ["cc", "-O2", "-std=c11", "-o", str(BENCH)] + [str(ROOT / "csrc" / s) for s in sources]
    cmd.append("-lm")
    subprocess.run(cmd, check=True, capture_output=True)
    return BENCH


def _environment() -> dict:
    return {
        "cpu": platform.processor() or platform.machine(),
        "machine": platform.machine(),
        "system": f"{platform.system()} {platform.release()}",
        "cc": subprocess.run(["cc", "--version"], capture_output=True, text=True).stdout.splitlines()[0],
        "python": platform.python_version(),
        "n": N,
        "py_n": PY_N,
    }


def _native_rows() -> list[dict]:
    exe = BENCH if BENCH.exists() else _build()
    out = subprocess.run([str(exe), str(N)], capture_output=True, text=True, check=True).stdout
    rows = []
    for line in out.splitlines()[1:]:
        op, fmt, n, ns = line.split(",")
        rows.append({"implementation": "c", "op": op, "format": fmt, "n": int(n),
                     "ns_per_op": float(ns), "note": ""})
    return rows


def _time(fn, repeats: int = 3) -> float:
    import time
    best = float("inf")
    for _ in range(repeats):
        start = time.perf_counter()
        fn()
        best = min(best, time.perf_counter() - start)
    return best


def _python_rows() -> list[dict]:
    import random
    from formats import _native

    if not _native.available():
        return [{"implementation": "python", "op": "unavailable", "format": "z128", "n": 0,
                 "ns_per_op": 0.0, "note": "csrc/libbzt.so is not built"}]
    rng = random.Random(7)
    fmt = get("z128")
    xs = [fmt.encode(rng.gauss(0, 4)) for _ in range(PY_N)]
    ys = [fmt.encode(rng.gauss(0, 4)) for _ in range(PY_N)]
    rows = []
    for op in ("add", "mul", "div"):
        elapsed = _time(lambda op=op: [getattr(fmt, op)(a, b) for a, b in zip(xs, ys)])
        rows.append({"implementation": "python", "op": op, "format": "z128", "n": PY_N,
                     "ns_per_op": elapsed / PY_N * 1e9, "note": "Fraction reference"})
    elapsed = _time(lambda: fmt.dot(xs[:512], ys[:512]))
    rows.append({"implementation": "python", "op": "dot_exact", "format": "z128", "n": 512,
                 "ns_per_op": elapsed / 512 * 1e9, "note": "Fraction reference"})
    elapsed = _time(lambda: _native.z_dot("z128", xs[:PY_N], ys[:PY_N]))
    rows.append({"implementation": "ctypes", "op": "dot_exact", "format": "z128", "n": PY_N,
                 "ns_per_op": elapsed / PY_N * 1e9, "note": "C through ctypes"})
    return rows


def run(out: Path) -> list[dict]:
    rows = _native_rows() + _python_rows()
    env = _environment()
    for row in rows:
        row.update({k: env[k] for k in ("cpu", "system", "cc", "python")})
    out.mkdir(parents=True, exist_ok=True)
    path = out / "c_arith.csv"
    fields = ["implementation", "op", "format", "n", "ns_per_op", "note", "cpu", "system", "cc",
              "python"]
    with path.open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    return rows
