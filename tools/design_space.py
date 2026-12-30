"""Where each 32-bit format sits on the (zone accuracy, relative accuracy) plane.

The counting theorems in `proofs/limits.md` say the plane has a hard boundary. This tool measures
where the implemented formats actually sit, with exact rational arithmetic, and prints the
non-dominated set. Nothing here is estimated: every error is `|x - decode(encode(x))|` computed in
`Fraction`, and every format is measured on the same values.

    python3 tools/design_space.py            # writes results/design_space.csv
"""

from __future__ import annotations

import csv
import pathlib
import random
import sys
from fractions import Fraction

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import modules  # noqa: E402,F401  (registers every format)
from core import get, names  # noqa: E402

OUT = ROOT / "results" / "design_space.csv"

FORMATS = ("p24", "a21h14", "a22", "a23", "z4", "z16", "z64", "z128", "posit32", "q1616")
SAMPLES = 4000


def _values():
    rng = random.Random(2024)
    zone = [Fraction(1) + Fraction(k * 3, SAMPLES) for k in range(SAMPLES)]      # [1,4)
    # 25 significant bits: not exactly representable in any format here, so the relative
    # error is the format's, not the sample's.
    wide = [Fraction(rng.randrange(1 << 24, 1 << 25), 1 << 25) * Fraction(2) ** rng.randrange(-60, 0)
            for _ in range(SAMPLES)]
    return zone, wide


def _worst_abs(fmt, values):
    worst = Fraction(0)
    for x in values:
        v = fmt.decode(fmt.encode(x))
        if isinstance(v, str):
            continue
        worst = max(worst, abs(x - v))
    return worst


def _worst_rel(fmt, values):
    worst = Fraction(0)
    for x in values:
        v = fmt.decode(fmt.encode(x))
        if isinstance(v, str):
            continue
        worst = max(worst, abs(x - v) / abs(x))
    return worst


def _monotone(fmt, samples=100000):
    """Canonical codes only: a bigger positive code must never decode to a smaller value.

    Reserved codes are excluded on purpose — a format is allowed to give them any value, and
    claiming an order over codes the encoder never emits would be measuring the wrong thing.
    """
    rng = random.Random(7)
    codes = sorted({rng.randrange(0, 1 << 31) for _ in range(samples)} |
                   {0, 1, (1 << 31) - 1})
    previous = None
    for code in codes:
        value = fmt.decode(code)
        if isinstance(value, str):
            continue
        if fmt.encode(value) != code:
            continue
        if previous is not None and value < previous:
            return False
        previous = value
    return True


def _specials(fmt):
    caps = fmt.capabilities()
    return all(caps.get(k) for k in ("signed_zero", "infinity", "nan"))


def main() -> int:
    zone, wide = _values()
    rows = []
    for name in FORMATS:
        if name not in names():
            continue
        fmt = get(name)
        rows.append({
            "format": name,
            "zone_abs_worst": float(_worst_abs(fmt, zone)),
            "wide_rel_worst": float(_worst_rel(fmt, wide)),
            "code_order_monotone": _monotone(fmt),
            "exact_specials": _specials(fmt),
            "zone": fmt.capabilities().get("zone", ""),
        })

    def dominated(row):
        for other in rows:
            if other is row:
                continue
            if (other["zone_abs_worst"] <= row["zone_abs_worst"]
                    and other["wide_rel_worst"] <= row["wide_rel_worst"]
                    and (other["zone_abs_worst"] < row["zone_abs_worst"]
                         or other["wide_rel_worst"] < row["wide_rel_worst"])):
                return True
        return False

    for row in rows:
        row["on_front"] = not dominated(row)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    print(f"{'format':10s} {'zone abs [1,4)':>16s} {'wide rel':>12s} {'front':>6s} "
          f"{'monotone':>9s} {'specials':>9s}")
    for row in sorted(rows, key=lambda r: r["zone_abs_worst"]):
        print(f"{row['format']:10s} {row['zone_abs_worst']:16.4e} {row['wide_rel_worst']:12.4e} "
              f"{str(row['on_front']):>6s} {str(row['code_order_monotone']):>9s} "
              f"{str(row['exact_specials']):>9s}")
    print(f"\nfront: {', '.join(r['format'] for r in rows if r['on_front'])}")
    print(f"csv:   {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
