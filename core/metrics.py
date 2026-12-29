"""Error metrics against an exact rational reference."""
from __future__ import annotations

from fractions import Fraction

from .format import SPECIALS, Format, to_fraction


def error_metrics(fmt: Format, value, code: int | None = None) -> dict:
    """Absolute and relative error of encoding `value`, exactly.

    Returns Fractions for `abs_err` / `rel_err` (None when the reference is zero or the
    decoded value is a special).
    """
    x = to_fraction(value)
    c = fmt.encode(x) if code is None else code
    got = fmt.decode(c)
    if isinstance(got, str) and got in SPECIALS:
        return {"code": c, "decoded": got, "abs_err": None, "rel_err": None,
                "special": got}
    err = abs(got - x)
    rel = None if x == 0 else err / abs(x)
    return {"code": c, "decoded": got, "abs_err": err, "rel_err": rel, "special": None}


def _pct(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return float("nan")
    k = (len(sorted_vals) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def summarize(errors: list[Fraction | None]) -> dict:
    vals = sorted(float(e) for e in errors if e is not None)
    if not vals:
        return {"n": 0}
    return {
        "n": len(vals),
        "max": vals[-1],
        "mean": sum(vals) / len(vals),
        "median": _pct(vals, 0.5),
        "p90": _pct(vals, 0.90),
        "p99": _pct(vals, 0.99),
        "p999": _pct(vals, 0.999),
    }
