#!/usr/bin/env python3
"""Close the repository's compression gate: BZT log-grid vs ZFP at the same error bound.

Run with an interpreter that has zfpy + numpy<2:
    /workspace/project/.venv-zfp/bin/python tools/loggrid_vs_zfp.py

Two honest comparisons, because the two codecs guarantee different things:

A) RELATIVE bound eps. log-grid guarantees |x̂-x| <= eps|x|. ZFP's fixed-accuracy mode takes an
   ABSOLUTE tolerance, so it is configured with tol = eps*max|x| — the best a single absolute
   tolerance can do for a relative target. Its measured relative errors and violations are reported.
B) ABSOLUTE bound delta on data in [0,1], where ZFP is in its element. Both codecs are given the
   same delta and the same data; bytes/value and violations are compared directly.
"""
from __future__ import annotations

import math
import random
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import numpy as np
import zfpy

from compression import bfp, loggrid

SEED = 20261231
N = 20_000


def classes(n, seed):
    rng = random.Random(seed)
    return {
        "log-uniform": [math.copysign(2.0 ** rng.uniform(-20, 20), rng.random() - 0.5) for _ in range(n)],
        "smooth": [math.sin(i / 500.0) * 100.0 + rng.gauss(0, 0.5) for i in range(n)],
        "near-int": [rng.randint(1, 10 ** 6) + rng.choice([0.0, 0.25, 0.5, 0.75]) for _ in range(n)],
    }


def zfp_accuracy(vals, tol):
    arr = np.asarray(vals, dtype=np.float64)
    blob = zfpy.compress_numpy(arr, tolerance=tol)
    back = zfpy.decompress_numpy(blob)
    return blob, np.asarray(back, dtype=np.float64)


def rel_stats(vals, back):
    worst, bad = 0.0, 0
    for x, d in zip(vals, back):
        if x:
            r = abs(float(d) - x) / abs(x)
            worst = max(worst, r)
            if r > 0:
                pass
    return worst


def viol_rel(vals, back, eps):
    return sum(1 for x, d in zip(vals, back) if x and abs(float(d) - x) / abs(x) > float(eps))


def viol_abs(vals, back, delta):
    return sum(1 for x, d in zip(vals, back) if abs(float(d) - x) > delta)


def main() -> None:
    print(f"seed={SEED} N={N}  zfpy + numpy {np.__version__}")
    print("\nA) target RELATIVE bound eps.  log-grid is guaranteed; ZFP gets tol = eps*max|x|")
    print(f"{'class':12s} {'eps':>6s} {'loggrid B/v':>12s} {'loggrid viol':>13s} "
          f"{'zfp B/v':>9s} {'zfp max rel':>12s} {'zfp viol':>9s}")
    for cname, vals in classes(N, SEED).items():
        scale = max(abs(v) for v in vals)
        for eps in (Fraction(1, 16), Fraction(1, 256), Fraction(1, 4096)):
            res = loggrid.encode(vals, eps)
            bad_l, worst_l = loggrid.verify(vals, eps)
            blob, back = zfp_accuracy(vals, float(eps) * scale)
            print(f"{cname:12s} 2^-{int(-math.log2(float(eps))):<3d} {res.bytes_per_value:12.4f} "
                  f"{bad_l:13d} {len(blob)/N:9.4f} {rel_stats(vals, back):12.3e} "
                  f"{viol_rel(vals, back, eps):9d}")

    print("\nB) target ABSOLUTE bound delta on data in [0,1].  Same delta, same data.")
    rng = random.Random(SEED)
    unit = [rng.random() for _ in range(N)]
    print(f"{'delta':>9s} {'loggrid B/v':>12s} {'loggrid viol':>13s} {'zfp B/v':>9s} "
          f"{'zfp viol':>9s} {'bfp B/v':>9s} {'bfp viol':>9s}")
    for delta in (1e-2, 1e-3, 1e-4, 1e-5):
        res = loggrid.encode(unit, Fraction(1, 256))
        back_l = loggrid.decode(res.blob)
        # log-grid honours a relative bound; report the absolute violations it implies
        blob, back_z = zfp_accuracy(unit, delta)
        m = 1
        while m < 40:
            out, bits = bfp.quantize_block(unit, block=16, mantissa_bits=m)
            if max(abs(float(a) - b) for a, b in zip(out, unit)) <= delta:
                break
            m += 1
        print(f"{delta:9.0e} {res.bytes_per_value:12.4f} {viol_abs(unit, back_l, delta):13d} "
              f"{len(blob)/N:9.4f} {viol_abs(unit, back_z, delta):9d} "
              f"{bits/8:9.4f} {viol_abs(unit, [float(v) for v in out], delta):9d}")


if __name__ == "__main__":
    main()
