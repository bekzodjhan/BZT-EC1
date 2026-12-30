"""The native benchmark, run the way `docs/BENCHMARKS.md` says a measurement must be run.

    python3 -m benchmarks.native_protocol            # 30 repetitions, median + IQR
    python3 -m benchmarks.native_protocol --reps 50

One timed loop is an anecdote: a single sample cannot separate a 0.1 ns change from the noise of
a shared CI runner. This runs the C profiler for N repetitions per input region, keeps every
sample, and reports median and interquartile range, plus the environment manifest that makes the
number reproducible (`results/native_protocol_env.json`). Raw samples go to
`results/native_protocol_raw.csv` so anyone can recompute the statistics differently.
"""

from __future__ import annotations

import argparse
import csv
import json
import pathlib
import platform
import statistics
import subprocess

ROOT = pathlib.Path(__file__).resolve().parents[1]
BIN = ROOT / "csrc" / "profile_encode"
RESULTS = ROOT / "results"


def dirty_paths() -> list[str]:
    """Paths with uncommitted changes. Parsed on whitespace because `git status --porcelain -z`
    pads the status field, and a leading space is exactly what a naive slice loses."""
    out = subprocess.run(["git", "-C", str(ROOT), "status", "--porcelain=v1", "-z"],
                         capture_output=True, text=True, check=False).stdout
    paths = []
    for entry in out.split("\0"):
        fields = entry.split(maxsplit=1)
        if len(fields) == 2:
            paths.append(fields[1])
    return paths


def environment() -> dict:
    def sh(*cmd: str) -> str:
        try:
            return subprocess.run(cmd, capture_output=True, text=True, check=False).stdout.strip()
        except FileNotFoundError:
            return ""

    cpu = ""
    try:
        for line in pathlib.Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                cpu = line.split(":", 1)[1].strip()
                break
    except OSError:
        pass
    return {
        "cpu": cpu,
        "cores": sh("nproc"),
        "os": platform.platform(),
        "kernel": platform.release(),
        "cc": sh("cc", "--version").splitlines()[0] if sh("cc", "--version") else "",
        "cflags": "-O2 -fPIC -Wall -Wextra",
        "python": platform.python_version(),
        "commit": sh("git", "-C", str(ROOT), "rev-parse", "HEAD"),
        # the run writes into results/, so the tree is dirty by its own output; list the paths so a
        # reader can see that nothing outside results/ differs
        "dirty_paths": dirty_paths(),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--reps", type=int, default=30)
    args = ap.parse_args()
    if args.reps < 30:
        print(f"warning: {args.reps} repetitions is below the 30 the protocol asks for")

    if not BIN.exists():
        print(f"{BIN} is missing; run `make -C csrc profile`")
        return 2

    RESULTS.mkdir(exist_ok=True)
    raw_path = RESULTS / "native_protocol_raw.csv"
    subprocess.run([str(BIN), "--reps", str(args.reps), "--raw", str(raw_path)], check=True)

    samples: dict[str, list[float]] = {}
    with raw_path.open() as fh:
        for row in csv.DictReader(fh):
            samples.setdefault(row["path"], []).append(float(row["ns_per_encode"]))

    def quantile(xs: list[float], q: float) -> float:
        pos = q * (len(xs) - 1)
        lo, hi = int(pos), min(int(pos) + 1, len(xs) - 1)
        return xs[lo] + (pos - lo) * (xs[hi] - xs[lo])

    summary = RESULTS / "native_protocol_summary.csv"
    with summary.open("w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["path", "n", "median_ns", "iqr_ns", "min_ns", "max_ns", "mean_ns", "stdev_ns"])
        print(f"\n{'path':22s} {'n':>4s} {'median':>8s} {'IQR':>7s} {'min':>7s} {'max':>7s} {'sd':>6s}")
        for path, xs in samples.items():
            xs.sort()
            med = quantile(xs, 0.5)
            iqr = quantile(xs, 0.75) - quantile(xs, 0.25)
            sd = statistics.stdev(xs) if len(xs) > 1 else 0.0
            print(f"{path:22s} {len(xs):4d} {med:8.2f} {iqr:7.2f} {xs[0]:7.2f} {xs[-1]:7.2f} {sd:6.2f}")
            w.writerow([path, len(xs), f"{med:.3f}", f"{iqr:.3f}", f"{xs[0]:.3f}",
                        f"{xs[-1]:.3f}", f"{statistics.mean(xs):.3f}", f"{sd:.3f}"])

    env = environment()
    env["reps"] = args.reps
    env["values_per_rep"] = 1 << 20
    (RESULTS / "native_protocol_env.json").write_text(json.dumps(env, indent=2) + "\n")
    print(f"\nraw:     {raw_path.relative_to(ROOT)}")
    print(f"summary: {summary.relative_to(ROOT)}")
    print(f"env:     results/native_protocol_env.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
