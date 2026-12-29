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


def test_requirements_round_trip():
    req = Requirements(max_rel_error=1e-6, exact_accumulation=True)
    assert req.as_dict() == {"max_rel_error": 1e-6, "exact_accumulation": True}


def test_empty_workload_is_refused():
    with pytest.raises(ValueError):
        choose([])
