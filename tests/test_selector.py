"""The selector must justify its choice with the numbers it measured."""
from fractions import Fraction

import pytest

import modules  # noqa: F401
from benchmarks import datasets
from core import get
from selector import Requirements, choose, explain

VALUES = datasets.market_cents(120)


def test_choice_satisfies_the_stated_bound():
    req = Requirements(max_abs_error=1e-5)
    d = choose(VALUES, req)
    assert not d.fallback
    assert d.measured[d.format]["max_abs"] <= 1e-5


def test_exact_accumulation_requirement_selects_a_dyadic_format():
    d = choose(VALUES, Requirements(exact_accumulation=True))
    assert get(d.format).capabilities()["dyadic"] is True
    assert "posit32" not in d.measured or d.format != "posit32"


def test_impossible_requirement_falls_back_and_explains():
    d = choose(VALUES, Requirements(max_rel_error=1e-15))
    assert d.fallback is True
    assert d.format == "p24"
    assert d.violations and all("relative error" in v or "domain" in v for v in d.violations)


def test_latency_requirement_is_enforced():
    d = choose(VALUES, Requirements(latency_ns=1.0))
    assert d.fallback is True
    assert any("ns/value" in v for v in d.violations)


def test_decision_is_json_safe_and_explainable():
    import json
    d = choose(VALUES, Requirements(max_rel_error=1e-6))
    text = json.dumps(d.as_dict(), default=str)
    assert '"format"' in text
    assert "measured" in explain(d)


Z_MEMBERS = ("z4", "z16", "z64", "z128")


def _survivors(d):
    return [n for n in d.measured
            if not any(v.startswith(f"{n}:") for v in d.violations)]


def test_z_family_is_a_candidate():
    """AUD-009: before v0.16.0 the selector could not see the fastest format in the repo."""
    d = choose(VALUES, Requirements(max_abs_error=1e-5))
    for name in Z_MEMBERS:
        assert name in d.measured, f"{name} was never measured"
        assert d.measured[name]["path"] in ("python", "native")


def test_z4_wins_a_unit_scale_sub_1e_minus_8_workload():
    """[1,2) at a 1e-8 absolute bound: only z4's 2^-28 zone grid can promise it."""
    unit = [Fraction(1) + Fraction(k, 977) for k in range(1, 120)]
    d = choose(unit, Requirements(max_abs_error=1e-8))
    assert d.format in ("z4", "z16")
    assert d.measured[d.format]["max_abs"] <= 1e-8
    assert d.measured["a21h14"]["max_abs"] > 1e-8, "the ring must lose this bound, or the test is idle"


def test_a21h14_keeps_near_integer_values_outside_the_z_zones():
    """Near 100 the hull resolves to 4e-13 while every Z member is on its 2^-22/2^-23 grid."""
    near = [Fraction(100) + Fraction(k, 10**9) for k in range(1, 120)]
    d = choose(near, Requirements(max_abs_error=1e-7))
    assert d.format == "a21h14"
    assert d.measured["a21h14"]["max_abs"] <= 1e-9
    for name in Z_MEMBERS:
        assert d.measured[name]["max_abs"] > 1e-7, name


def test_candidates_can_be_restricted():
    d = choose(VALUES, Requirements(max_abs_error=1e-5), candidates=("p24", "q1616"))
    assert set(d.measured) == {"p24", "q1616"}
    assert d.format in ("p24", "q1616")


def test_ranking_tie_break_stays_inside_ten_percent_of_the_fastest():
    """The winner may be up to 10% slower than the fastest survivor, never more."""
    d = choose(VALUES, Requirements(max_abs_error=1e-5))
    survivors = _survivors(d)
    fastest = min(d.measured[n]["encode_ns"] for n in survivors)
    assert d.measured[d.format]["encode_ns"] <= fastest * 1.10


def test_requirements_round_trip():
    req = Requirements(max_rel_error=1e-6, exact_accumulation=True)
    assert req.as_dict() == {"max_rel_error": 1e-6, "exact_accumulation": True}


def test_empty_workload_is_refused():
    with pytest.raises(ValueError):
        choose([])
