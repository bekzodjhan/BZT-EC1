#!/usr/bin/env python3
"""Audit: BZT log-grid vs the repository's block-floating-point baseline at the same bound.

Protocol (docs/BENCHMARK_PROTOCOL.md): same data, same error bound, measured error, not assumed.
Run: python3 tools/loggrid_audit.py
"""
from __future__ import annotations

import math
import random
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from compression import bfp, loggrid

SEED = 20261231
N = 20_000
EPSS = (Fraction(1, 16), Fraction(1, 64), Fraction(1, 256), Fraction(1, 1024))


def classes(n, seed):
    rng = random.Random(seed)
    return {
        "log-uniform": [math.copysign(2.0 ** rng.uniform(-20, 20), rng.random() - 0.5) for _ in range(n)],
        "smooth": [math.sin(i / 500.0) * 100.0 + rng.gauss(0, 0.5) for i in range(n)],
        "near-int": [rng.randint(1, 10 ** 6) + rng.choice([0.0, 0.25, 0.5, 0.75]) for _ in range(n)],
        "uniform": [rng.uniform(-1, 1) for _ in range(n)],
    }


def rel_err(vals, back):
    worst = 0.0
    for x, d in zip(vals, back):
        if x:
            worst = max(worst, abs(d - x) / abs(x))
    return worst


def bfp_at_bound(vals, eps):
    """Smallest mantissa_bits whose MEASURED relative error meets eps; returns (bits/value, err)."""
    for m in range(1, 32):
        out, bits = bfp.quantize_block(vals, block=16, mantissa_bits=m)
        e = rel_err(vals, [float(v) for v in out])
        if e <= float(eps):
            return bits, e
    return float("nan"), float("inf")


def main() -> None:
    print(f"seed={SEED} N={N}  bound = relative, checked on every value")
    print(f"{'class':12s} {'eps':>6s} {'loggrid B/v':>12s} {'loggrid err':>12s} "
          f"{'bfp bits/v':>11s} {'bfp B/v':>9s} {'bfp err':>10s}")
    for cname, vals in classes(N, SEED).items():
        for eps in EPSS:
            res = loggrid.encode(vals, eps)
            bad, worst = loggrid.verify(vals, eps)
            assert bad == 0, f"loggrid breached the bound on {cname} eps={eps}"
            bits, berr = bfp_at_bound(vals, eps)
            print(f"{cname:12s} 2^-{int(-math.log2(float(eps))):<3d} {res.bytes_per_value:12.4f} "
                  f"{worst:12.3e} {bits:11.2f} {bits/8:9.4f} {berr:10.3e}")


if __name__ == "__main__":
    main()
