"""Workload-driven format selection.

Policy, in order:

1. capability filter   -- drop candidates that cannot express what the workload needs
                          (infinity, signed zero, exact accumulation, bit budget).
2. measurement         -- encode the sample with every survivor, exactly; record max/median
                          absolute and relative error, refusals, and measured encode time.
3. requirement filter  -- drop candidates that violate a stated error bound or latency budget.
4. ranking             -- fastest survivor first, then smallest error. Within 10% of the
                          fastest, the smaller relative error wins: a format that is 3% slower
                          but twice as accurate is the better product choice, and a timing
                          difference inside the noise floor must not decide it.
5. fallback            -- if nothing survives, return `p24` (binary32) with `fallback=True` and
                          the exact list of violations. A fallback is never silent.

The reason string always contains the numbers the decision was based on, so a reader can audit
the choice without re-running anything.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from fractions import Fraction

from core import BztError, get, names
from core.format import to_fraction

# The Z family is a candidate set, not a default: z4 owns [1,4) at 2^-28, z128 owns [1,128) at
# 2^-23 with a 15x faster Python encoder than A21H. Leaving them out made the selector unable to
# recommend the fastest format in the repository (AUD-009).
DEFAULT_CANDIDATES = ("a21h14", "p24", "q1616", "posit32",
                      "z4", "z16", "z64", "z128")
TIE_FRACTION = 0.10
SAMPLE_LIMIT = 200
TIMING_REPEATS = 3


@dataclass(frozen=True)
class Requirements:
    """What the workload needs. All bounds are optional; None means "no constraint"."""

    max_rel_error: float | None = None
    max_abs_error: float | None = None
    latency_ns: float | None = None
    memory_bits: int | None = None
    exact_accumulation: bool = False
    determinism: bool = False
    need_infinity: bool = False
    need_signed_zero: bool = False
    min_value: float | None = None
    max_value: float | None = None

    def as_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v not in (None, False)}


@dataclass
class Decision:
    format: str
    fallback: bool
    reason: str
    measured: dict = field(default_factory=dict)
    violations: list[str] = field(default_factory=list)
    requirements: dict = field(default_factory=dict)
    tradeoffs: str = ""

    def as_dict(self) -> dict:
        return {
            "format": self.format,
            "fallback": self.fallback,
            "reason": self.reason,
            "violations": self.violations,
            "requirements": self.requirements,
            "tradeoffs": self.tradeoffs,
            "measured": self.measured,
        }


def _capabilities_ok(fmt, req: Requirements) -> tuple[bool, str]:
    caps = fmt.capabilities()
    if (req.exact_accumulation or req.determinism) and not caps.get("dyadic"):
        return False, "no exact accumulation (not a dyadic format)"
    if req.need_infinity and not caps.get("infinity"):
        return False, "no infinity"
    if req.need_signed_zero and not caps.get("signed_zero"):
        return False, "no signed zero"
    if req.memory_bits is not None and fmt.info.bits > req.memory_bits:
        return False, f"{fmt.info.bits} bits > {req.memory_bits}"
    return True, ""


def _measure(fmt, values: list[Fraction]) -> dict:
    abs_err, rel_err = [], []
    refusals = 0
    for x in values:
        try:
            code = fmt.encode(x)
        except BztError:
            refusals += 1
            continue
        got = fmt.decode(code)
        if isinstance(got, str):
            refusals += 1
            continue
        err = abs(got - x)
        abs_err.append(err)
        if x != 0:
            rel_err.append(err / abs(x))
    sample = values[:SAMPLE_LIMIT]
    native_encode, path = _native_encoder(fmt)
    times = []
    for _ in range(TIMING_REPEATS):
        t0 = time.perf_counter()
        if native_encode is not None:
            for x in sample:
                native_encode(float(x))
        else:
            for x in sample:
                fmt.encode(x)
        times.append((time.perf_counter() - t0) / len(sample) * 1e9)
    times.sort()
    return {
        "max_abs": float(max(abs_err)) if abs_err else float("nan"),
        "median_abs": float(sorted(abs_err)[len(abs_err) // 2]) if abs_err else float("nan"),
        "max_rel": float(max(rel_err)) if rel_err else float("nan"),
        "median_rel": float(sorted(rel_err)[len(rel_err) // 2]) if rel_err else float("nan"),
        "refusals": refusals,
        "encode_ns": times[len(times) // 2],
        "path": path,
        "bits": fmt.info.bits,
    }


Z_MEMBERS = ("z4", "z16", "z64", "z128")


def _native_encoder(fmt):
    """(encoder, path) for the formats that have a C implementation.

    Timing a native format through Python while timing its rival natively is an 8x bias, not a
    measurement: before v0.16.0 only a21h14 took this branch, so every Z member looked slow
    (AUD-010). A missing library returns (None, "python") rather than a silently mixed column.
    """
    try:
        from formats import _native
    except ImportError:
        return None, "python"
    if not _native.available():
        return None, "python"
    if fmt.name == "a21h14":
        return _native.encode, "native"
    if fmt.name in Z_MEMBERS:
        name = fmt.name
        return (lambda value, n=name: _native.z_encode(n, value)), "native"
    return None, "python"


def choose(values, requirements: Requirements | None = None,
           candidates: tuple[str, ...] = DEFAULT_CANDIDATES) -> Decision:
    req = requirements or Requirements()
    sample = [to_fraction(v) for v in list(values)[:1000]]
    if not sample:
        raise ValueError("the selector needs at least one value")

    rejected: list[str] = []
    measured: dict[str, dict] = {}
    survivors: list[str] = []
    for name in candidates:
        fmt = get(name)
        ok, why = _capabilities_ok(fmt, req)
        if not ok:
            rejected.append(f"{name}: {why}")
            continue
        m = _measure(fmt, sample)
        measured[name] = m
        if m["refusals"]:
            rejected.append(f"{name}: {m['refusals']} value(s) outside its domain")
            continue
        if req.max_rel_error is not None and m["max_rel"] > req.max_rel_error:
            rejected.append(f"{name}: max relative error {m['max_rel']:.3e} > "
                            f"{req.max_rel_error:.3e}")
            continue
        if req.max_abs_error is not None and m["max_abs"] > req.max_abs_error:
            rejected.append(f"{name}: max absolute error {m['max_abs']:.3e} > "
                            f"{req.max_abs_error:.3e}")
            continue
        if req.latency_ns is not None and m["encode_ns"] > req.latency_ns:
            rejected.append(f"{name}: {m['encode_ns']:.0f} ns/value > {req.latency_ns:.0f}")
            continue
        survivors.append(name)

    if not survivors:
        fallback = "p24"
        return Decision(
            format=fallback, fallback=True,
            reason=("no candidate satisfies the requirements; falling back to binary32 "
                    "(24-bit significand). The violated constraints are listed below, with the "
                    "measured numbers that caused the rejection."),
            measured=measured, violations=rejected, requirements=req.as_dict(),
            tradeoffs="binary32 has the widest relative precision here but no absolute-error "
                      "zone; it cannot promise a sub-2^-24 relative bound either.",
        )

    survivors.sort(key=lambda n: (measured[n]["encode_ns"], measured[n]["max_rel"]))
    best = survivors[0]
    fastest_ns = measured[best]["encode_ns"]
    near = [n for n in survivors
            if measured[n]["encode_ns"] <= fastest_ns * (1 + TIE_FRACTION)]
    if len(near) > 1:
        best = min(near, key=lambda n: (measured[n]["max_rel"], measured[n]["encode_ns"]))
    runner_up = survivors[1] if len(survivors) > 1 else None
    m = measured[best]
    reason = (f"{best} is the fastest candidate that meets every requirement: "
              f"max relative error {m['max_rel']:.3e}, max absolute error {m['max_abs']:.3e}, "
              f"{m['encode_ns']:.0f} ns/value measured on {len(sample)} values.")
    if runner_up:
        r = measured[runner_up]
        reason += (f" {runner_up} was rejected by the ranking (slower: {r['encode_ns']:.0f} "
                   f"ns/value) even though its max relative error is {r['max_rel']:.3e}.")
    tradeoffs = _tradeoffs(best, measured)
    return Decision(format=best, fallback=False, reason=reason, measured=measured,
                    violations=rejected, requirements=req.as_dict(), tradeoffs=tradeoffs)


def _tradeoffs(best: str, measured: dict) -> str:
    if best not in measured:
        return ""
    parts = []
    m = measured[best]
    for other, om in measured.items():
        if other == best:
            continue
        if om["max_rel"] and m["max_rel"]:
            ratio = om["max_rel"] / m["max_rel"]
            if ratio > 1.5 or ratio < 1 / 1.5:
                parts.append(f"vs {other}: relative error {ratio:.2f}x "
                             f"({'worse' if ratio > 1 else 'better'} for {best})")
        if om["encode_ns"] and m["encode_ns"]:
            speed = om["encode_ns"] / m["encode_ns"]
            if speed > 1.5 or speed < 1 / 1.5:
                parts.append(f"vs {other}: {speed:.2f}x encode speed")
    return "; ".join(parts) if parts else "no material trade-off against the other candidates"


def explain(decision: Decision) -> str:
    lines = [f"format      : {decision.format}"
             + ("   [FALLBACK]" if decision.fallback else ""),
             f"requirements: {decision.requirements or 'none'}",
             f"reason      : {decision.reason}"]
    if decision.tradeoffs:
        lines.append(f"trade-offs  : {decision.tradeoffs}")
    if decision.violations:
        lines.append("rejected    :")
        lines.extend(f"  - {v}" for v in decision.violations)
    lines.append("measured    :")
    lines.append(f"  {'format':<10}{'max rel':>12}{'max abs':>12}{'median abs':>12}"
                 f"{'ns/value':>11}  path")
    for name, m in decision.measured.items():
        lines.append(f"  {name:<10}{m['max_rel']:>12.3e}{m['max_abs']:>12.3e}"
                     f"{m['median_abs']:>12.3e}{m['encode_ns']:>11.0f}  {m.get('path', '')}")
    return "\n".join(lines)
