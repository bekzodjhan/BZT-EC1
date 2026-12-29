"""Benchmark protocol: record the environment, repeat every timing, report median and IQR.

No number leaves this module without the environment that produced it.
"""
from __future__ import annotations

import platform
import statistics
import subprocess
import time
from pathlib import Path


def _cpu_model() -> str:
    try:
        text = Path("/proc/cpuinfo").read_text()
    except OSError:
        return platform.processor() or "unknown"
    for line in text.splitlines():
        if line.lower().startswith("model name"):
            return line.split(":", 1)[1].strip()
    return "unknown"


def _gcc_version() -> str:
    try:
        out = subprocess.run(["gcc", "--version"], capture_output=True, text=True, timeout=5)
        return out.stdout.splitlines()[0] if out.returncode == 0 else "absent"
    except (OSError, subprocess.SubprocessError):
        return "absent"


def environment() -> dict:
    return {
        "cpu": _cpu_model(),
        "cores": str(__import__("os").cpu_count()),
        "os": f"{platform.system()} {platform.release()}",
        "arch": platform.machine(),
        "python": platform.python_version(),
        "python_impl": platform.python_implementation(),
        "gcc": _gcc_version(),
        "timer": "time.perf_counter",
        "repeats": "5",
    }


def time_repeats(fn, repeats: int = 5) -> dict:
    """Run `fn` `repeats` times; return seconds per run (median, IQR, min, max)."""
    samples = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        samples.append(time.perf_counter() - t0)
    samples.sort()
    q1, _, q3 = statistics.quantiles(samples, n=4, method="inclusive")
    return {"median": statistics.median(samples), "iqr": q3 - q1,
            "min": samples[0], "max": samples[-1], "n": len(samples)}


def ns_per_op(stats: dict, ops: int) -> dict:
    return {k: (v * 1e9 / ops if k in ("median", "iqr", "min", "max") else v)
            for k, v in stats.items()}
