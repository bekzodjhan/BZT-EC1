"""Zone-width ablation: does `N = 7` earn its place? (O1 in BZT_RESEARCH_OPPORTUNITIES)

The payload is 29 bits, so `N + F = 29`: widening the absolute-error zone to `[1, 2^N)` costs ring
fraction bits one for one. This suite measures every `N` in 5..9 on every dataset and reports the
numbers a decision needs: absolute error (the zone's promise), relative error (the price of the
zone) and how much of each dataset actually falls inside the zone.

`a21h_n7` is the same format as `a21h14`; if their rows ever differ, the factory is wrong.
"""
from __future__ import annotations

import csv
from pathlib import Path

import modules  # noqa: F401
from benchmarks import datasets
from core import get
from core.metrics import ulp_error
from core.format import to_fraction

ZONES = (5, 6, 7, 8, 9)


def _row(fmt, values, set_name: str) -> dict:
    """Split the errors by where the value lands: inside the zone or outside it.

    Mixing the two hides the trade-off, because BODY does not depend on the zone width at all
    while the ring grids do.
    """
    abs_in, abs_out, rel_in, rel_out, ulp_err = [], [], [], [], []
    in_zone = flushed = 0
    for x in values:
        x = to_fraction(x)
        got = fmt.decode(fmt.encode(x))
        if isinstance(got, str):
            continue
        err = abs(got - x)
        inside = 1 <= abs(x) < fmt.engine.zone
        if inside:
            in_zone += 1
            abs_in.append(err)
            if x != 0:
                rel_in.append(err / abs(x))
        else:
            abs_out.append(err)
            if x != 0:
                rel_out.append(err / abs(x))
                if got == 0:
                    flushed += 1
        u = ulp_error(fmt, x)
        if u is not None:
            ulp_err.append(u)
    a_in, a_out = sorted(abs_in), sorted(abs_out)
    r_out, u = sorted(rel_out), sorted(ulp_err)
    return {
        "dataset": set_name,
        "format": fmt.name,
        "zone_width": fmt.engine.N,
        "ring_bits": fmt.engine.F,
        "in_zone": in_zone,
        "n": len(values),
        "max_abs": float(a_in[-1]) if a_in else float("nan"),
        "median_abs_zone": float(a_in[len(a_in) // 2]) if a_in else float("nan"),
        "max_abs_out": float(a_out[-1]) if a_out else float("nan"),
        "max_rel_out": float(r_out[-1]) if r_out else float("nan"),
        "median_rel_out": float(r_out[len(r_out) // 2]) if r_out else float("nan"),
        "flushed_to_zero": flushed,
        "max_ulp": float(u[-1]) if u else float("nan"),
        "violations_2^-20": sum(1 for e in abs_in + abs_out if e > to_fraction(1) / (1 << 20)),
    }


def run(out: Path, n: int = 400) -> list[dict]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = []
    for set_name, values in datasets.all_sets(n):
        for zone in ZONES:
            rows.append(_row(get(f"a21h_n{zone}"), values, set_name))
    path = out / "zone_width.csv"
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    write_summary(summary(rows), out / "zone_width_summary.csv")
    return rows


def write_summary(rows: list[dict], path: Path) -> None:
    """The README's ablation table is this, not the per-row file.

    It was computed by `summary()` and then dropped, so the table could not be
    re-checked from the repository. Persisting it is the whole fix.
    """
    path = Path(path)
    with path.open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def summary(rows: list[dict]) -> list[dict]:
    """Per zone width: the two numbers the decision needs, kept apart.

    * `median_abs_zone` -- median of the per-dataset medians *inside* the zone: the promise.
    * `worst_rel_out`   -- worst relative error *outside* the zone: the price.
    """
    by_zone: dict[int, list[dict]] = {}
    for r in rows:
        by_zone.setdefault(r["zone_width"], []).append(r)
    out = []
    for zone, group in sorted(by_zone.items()):
        meds = sorted(r["median_abs_zone"] for r in group if r["median_abs_zone"] == r["median_abs_zone"])
        rels = [r["max_rel_out"] for r in group if r["max_rel_out"] == r["max_rel_out"]]
        out.append({
            "zone_width": zone,
            "ring_bits": group[0]["ring_bits"],
            "median_abs_zone": meds[len(meds) // 2] if meds else float("nan"),
            "worst_rel_out": max(rels) if rels else float("nan"),
            "total_violations_2^-20": sum(r["violations_2^-20"] for r in group),
            "in_zone_share": sum(r["in_zone"] for r in group) / sum(r["n"] for r in group),
            "flushed_to_zero": sum(r["flushed_to_zero"] for r in group),
        })
    return out
