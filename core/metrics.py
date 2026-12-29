"""Error and quality metrics against an exact rational reference.

Everything here returns exact `Fraction` values where the quantity is exact; conversion to
float happens only in the reporting layer (`summarize`). ULP and norm errors are defined
against the format itself, not against binary64.
"""
from __future__ import annotations

import math
from fractions import Fraction

from .format import SPECIALS, Format, to_fraction


def error_metrics(fmt: Format, value, code: int | None = None) -> dict:
    """Absolute and relative error of encoding `value`, exactly."""
    x = to_fraction(value)
    c = fmt.encode(x) if code is None else code
    got = fmt.decode(c)
    if isinstance(got, str) and got in SPECIALS:
        return {"code": c, "decoded": got, "abs_err": None, "rel_err": None, "special": got}
    err = abs(got - x)
    rel = None if x == 0 else err / abs(x)
    return {"code": c, "decoded": got, "abs_err": err, "rel_err": rel, "special": None}


def ulp_at(fmt: Format, code: int) -> Fraction | None:
    """Width of the interval the code owns, measured through neighbouring codes.

    Only valid when code order equals value order (p24, q1616). Formats that order codes by
    class (A21H) must implement `Format.ulp`; this function is the last-resort fallback.
    """
    value = fmt.decode(code)
    if isinstance(value, str):
        return None
    for neighbour in (code + 1, code - 1):
        if 0 <= neighbour <= fmt.max_code:
            other = fmt.decode(neighbour)
            if not isinstance(other, str) and other != value:
                return abs(other - value)
    return None


def ulp_error(fmt: Format, value, code: int | None = None) -> Fraction | None:
    """|error| expressed in ULP of the format at that value.

    Uses `fmt.ulp(value)` when the format reports its own grid, and only falls back to the
    neighbour-code estimate otherwise. The fallback is wrong for any format whose code order
    differs from its value order, which is why A21H overrides `ulp`.
    """
    x = to_fraction(value)
    c = fmt.encode(x) if code is None else code
    got = fmt.decode(c)
    if isinstance(got, str):
        return None
    width = fmt.ulp(x) or ulp_at(fmt, c)
    if not width:
        return None
    return abs(got - x) / width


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
        "rmse": math.sqrt(sum(v * v for v in vals) / len(vals)),
    }


def _pct(sorted_vals: list[float], p: float) -> float:
    if not sorted_vals:
        return float("nan")
    k = (len(sorted_vals) - 1) * p
    lo, hi = int(k), min(int(k) + 1, len(sorted_vals) - 1)
    return sorted_vals[lo] + (sorted_vals[hi] - sorted_vals[lo]) * (k - lo)


def norm_error(reference: list[Fraction], decoded: list[Fraction]) -> dict:
    """L1, L2 and L-infinity error of a vector, relative to the reference norm."""
    if len(reference) != len(decoded):
        raise ValueError("vector length mismatch")
    diffs = [a - b for a, b in zip(reference, decoded)]
    l1 = sum(abs(d) for d in diffs)
    l2 = math.sqrt(float(sum((d * d for d in diffs), Fraction(0))))
    linf = max((abs(d) for d in diffs), default=Fraction(0))
    ref_l2 = math.sqrt(float(sum((r * r for r in reference), Fraction(0)))) or 1.0
    return {
        "l1": float(l1),
        "l2": l2,
        "linf": float(linf),
        "rel_l2": l2 / ref_l2,
    }


def bound_violations(errors: list[Fraction | None], bound: Fraction) -> int:
    """How many values exceed a promised error bound. A promise is only a promise at 0."""
    return sum(1 for e in errors if e is not None and e > bound)
