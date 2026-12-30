"""Benchmark protocol: record the environment, repeat every timing, report median and IQR.

No number leaves this module without the environment that produced it.
"""
from __future__ import annotations

import hashlib
import os
import platform
import statistics
import subprocess
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

# 30 repetitions, the same count `docs/BENCHMARKS.md` requires of the native protocol. A single
# timed loop cannot separate a real change from CI noise, and a median of five is still a coin
# toss on a shared runner.
REPEATS = int(os.environ.get("BZT_BENCH_REPEATS", "30"))


def dirty_paths(root: Path | None = None) -> list[str]:
    """Paths with uncommitted changes, from `git status --porcelain=v1 -z`.

    The `-z` stream is `<XY> <space> <path> NUL`, and a rename or copy emits its source path as
    the *next* NUL-separated entry, with no status of its own. Slicing each entry naively drops
    the leading space of an unstaged ` M` line and turns a rename's source into a bogus path.
    """
    out = subprocess.run(["git", "-C", str(root or ROOT), "status", "--porcelain=v1", "-z"],
                         capture_output=True, text=True, check=False).stdout
    entries = out.split("\0")
    paths: list[str] = []
    index = 0
    while index < len(entries):
        entry = entries[index]
        index += 1
        if len(entry) < 4:
            continue
        status, path = entry[:2], entry[3:]
        paths.append(path)
        if status[0] in "RC" or status[1] in "RC":
            if index < len(entries) and entries[index]:
                paths.append(entries[index])
                index += 1
    return paths


def _git(*args: str) -> str:
    out = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True,
                         check=False)
    return out.stdout.strip() if out.returncode == 0 else ""


def _spec_hash() -> str:
    spec = ROOT / "spec" / "a21h14.json"
    return hashlib.sha256(spec.read_bytes()).hexdigest()[:16] if spec.exists() else ""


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
        "repeats": str(REPEATS),
        "commit": _git("rev-parse", "--short", "HEAD"),
        "dirty_paths": ";".join(dirty_paths()),
        "spec_sha256_16": _spec_hash(),
    }


def time_repeats(fn, repeats: int | None = None) -> dict:
    """Run `fn` `repeats` times after one untimed warmup; return seconds per run."""
    repeats = REPEATS if repeats is None else repeats
    fn()                       # warmup: page in the code, fill the branch predictor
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
