"""ULP, norm and bound-violation metrics."""
from fractions import Fraction

import pytest

import modules  # noqa: F401
from core import get
from core.format import to_fraction
from core.metrics import bound_violations, norm_error, summarize, ulp_at, ulp_error


def test_p24_ulp_at_one_is_2_to_the_minus_23():
    fmt = get("p24")
    assert ulp_at(fmt, fmt.encode(1)) == Fraction(1, 1 << 23)
    assert ulp_at(fmt, fmt.encode(2)) == Fraction(1, 1 << 22)


def test_a21h_ulp_inside_the_zone_is_smaller_than_binary32():
    """Use the format's own `ulp`: `ulp_at` walks code+1, which is invalid for A21H."""
    a21h, p24 = get("a21h14"), get("p24")
    assert a21h.ulp(Fraction(1)) <= p24.ulp(Fraction(1))
    assert a21h.ulp(Fraction("100.5")) < p24.ulp(Fraction("100.5"))
    assert a21h.ulp(Fraction("1.0000001")) < p24.ulp(Fraction("1.0000001")) / 1000


def test_ulp_at_is_only_valid_when_code_order_equals_value_order():
    """The pitfall that made the A21H ULP wrong: code+1 is a different class, not a neighbour."""
    a21h = get("a21h14")
    code = a21h.encode("100.5")
    assert ulp_at(a21h, code) != a21h.ulp(Fraction("100.5"))


def test_ulp_error_is_bounded_by_half_a_step():
    fmt = get("p24")
    for x in (Fraction(1, 3), Fraction(10, 7), Fraction(1000, 7)):
        assert ulp_error(fmt, x) <= Fraction(1, 2)


def test_norm_error_of_an_exact_vector_is_zero():
    values = [Fraction(1), Fraction(-2), Fraction(3, 4)]
    assert norm_error(values, values)["rel_l2"] == 0


def test_norm_error_grows_with_a_perturbation():
    values = [Fraction(1), Fraction(1), Fraction(1)]
    perturbed = [Fraction(1), Fraction(1), Fraction(1) + Fraction(1, 1000)]
    assert norm_error(values, perturbed)["linf"] == pytest.approx(0.001)


def test_bound_violations_counts_only_real_violations():
    errors = [Fraction(1, 100), None, Fraction(1, 10), Fraction(1, 1000)]
    assert bound_violations(errors, Fraction(1, 20)) == 1


def test_summarize_includes_rmse():
    s = summarize([Fraction(3), Fraction(4)])
    assert s["n"] == 2
    assert s["rmse"] == pytest.approx((12.5) ** 0.5)
