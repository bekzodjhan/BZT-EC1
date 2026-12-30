"""Does the engine choose the canonical code, on real data rather than on my favourite cases?

`benchmarks/nearest.py` checks that the *value* of the chosen code is nearest. That leaves the
choice itself untested: two different codes can hold values that look equally near once rounded,
and the tie-break, the BODY-versus-ring decision and the ±2 seed window all live there.
`modules/numeric/independent_encode.py` decides the same question from the spec alone (bisection on
the exact decode, no seed, no window), so agreement between the two is evidence about canonicality.

Writes `results/independent_encode.csv`: per format and dataset the agreement rate, plus the
largest value gap (in format ULP) between the engine's choice and the independent one.
"""
from __future__ import annotations

import csv
from pathlib import Path

import modules  # noqa: F401
from benchmarks import datasets
from core import get
from modules.numeric.independent_encode import encoder_for

FORMATS = ("a21h14", "a21h14_n9", "a21h1h", "a21h1u")
OUT = Path(__file__).resolve().parents[1] / "results" / "independent_encode.csv"


def run(samples: int = 400) -> Path:
    rows = []
    for name in FORMATS:
        fmt = get(name)
        enc = encoder_for(fmt)
        for ds_name, values in datasets.all_sets(samples):
            same = diff = 0
            worst = 0.0
            example = ""
            for x in values:
                want = fmt.encode(x)
                got = enc.encode(x)
                if got == want:
                    same += 1
                    continue
                diff += 1
                try:
                    ulp = abs(fmt.decode(got) - fmt.decode(want)) / fmt.ulp(x)
                    gap = float(ulp)
                except Exception:                       # noqa: BLE001 - report, never crash a run
                    gap = float("inf")
                if gap >= worst:
                    worst, example = gap, f"{fmt.encode(x):#010x} vs {fmt.encode(got):#010x} at {float(x)!r}"
            total = same + diff
            rows.append({
                "format": name, "dataset": ds_name, "values": total,
                "agree": same, "differ": diff,
                "agree_rate": f"{same / total:.6f}" if total else "nan",
                "worst_ulp": f"{worst:.3f}", "example": example,
            })
    OUT.parent.mkdir(exist_ok=True)
    with OUT.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return OUT


if __name__ == "__main__":
    path = run()
    print(path.read_text())
