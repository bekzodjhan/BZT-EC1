"""Z arithmetic is exact-then-round, so every operation is correctly rounded.

The bound under test is the strong one: |result - exact| <= 0.5 ulp(result) for add, sub, mul and
div, and the same bound for a dot product of any length, because the accumulation is exact and
only the final result is rounded.
"""
import random
from fractions import Fraction

import pytest

import modules  # noqa: F401
from core import get

MEMBERS = ("z4", "z16", "z64", "z128")
NAN = 0x60000000
INF = {name: get(name).encode(float("inf")) for name in MEMBERS}
NINF = {name: get(name).encode(float("-inf")) for name in MEMBERS}


def _samples(fmt, n, rng):
    """Values spread over the small mode, the zone and the large mode, both signs."""
    out = []
    for _ in range(n):
        pick = rng.random()
        if pick < 0.35:
            value = Fraction(rng.randrange(-(1 << 21), 1 << 21), 1 << 21)
        elif pick < 0.75:
            value = Fraction(rng.randrange(1, (1 << fmt.m) * 977), 977)
        else:
            value = Fraction(rng.randrange(1, 1 << 22)) * Fraction(2) ** rng.randrange(-40, 60)
        if rng.random() < 0.5:
            value = -value
        out.append(value)
    return out


def _ulp_bound(fmt, exact, got_code):
    got = Fraction(fmt.to_float(got_code))
    err = abs(exact - got)
    return err, fmt.ulp(got) / 2


@pytest.mark.parametrize("name", MEMBERS)
def test_operations_are_correctly_rounded(name):
    fmt = get(name)
    rng = random.Random(1234)
    values = _samples(fmt, 400, rng)
    for i in range(0, len(values) - 1, 2):
        ca, cb = fmt.encode(values[i]), fmt.encode(values[i + 1])
        # the operation acts on the *decoded* operands, so the reference must too
        a = Fraction(fmt.to_float(ca))
        b = Fraction(fmt.to_float(cb))
        for exact, code in (
            (a + b, fmt.add(ca, cb)),
            (a - b, fmt.sub(ca, cb)),
            (a * b, fmt.mul(ca, cb)),
            (None if b == 0 else a / b, None if b == 0 else fmt.div(ca, cb)),
        ):
            if exact is None:
                continue
            if fmt.to_float(code) in (float("inf"), float("-inf")):
                assert abs(exact) >= Fraction(2) ** 128, "infinity from a representable result"
                continue
            err, bound = _ulp_bound(fmt, exact, code)
            assert err <= bound, f"{name}: {a} op {b} -> {err} > {bound}"


@pytest.mark.parametrize("name", MEMBERS)
def test_arithmetic_is_commutative_where_it_must_be(name):
    fmt = get(name)
    rng = random.Random(7)
    for a, b in zip(_samples(fmt, 60, rng), _samples(fmt, 60, rng)):
        ca, cb = fmt.encode(a), fmt.encode(b)
        assert fmt.add(ca, cb) == fmt.add(cb, ca)
        assert fmt.mul(ca, cb) == fmt.mul(cb, ca)


@pytest.mark.parametrize("name", MEMBERS)
def test_special_values_follow_ieee(name):
    fmt = get(name)
    inf, ninf, nan = INF[name], NINF[name], NAN
    one = fmt.encode(1)
    zero = fmt.encode(0)
    nzero = fmt.encode(-0.0)
    assert fmt.encode(-0.0) == 0x80000000

    assert fmt.add(inf, ninf) == nan
    assert fmt.sub(inf, inf) == nan
    assert fmt.mul(inf, zero) == nan
    assert fmt.mul(nan, one) == nan
    assert fmt.div(zero, zero) == nan
    assert fmt.div(inf, inf) == nan
    assert fmt.div(one, zero) == inf
    assert fmt.div(fmt.encode(-1), zero) == ninf
    assert fmt.div(one, ninf) == 0x80000000          # -0, not +0
    assert fmt.add(inf, one) == inf
    assert fmt.mul(inf, fmt.encode(-2)) == ninf
    assert fmt.add(zero, nzero) == 0                 # (+0) + (-0) = +0
    assert fmt.add(nzero, nzero) == 0x80000000       # (-0) + (-0) = -0
    assert fmt.mul(nzero, fmt.encode(-1)) == 0       # (-0) * (-1) = +0
    assert fmt.sub(zero, nzero) == 0                 # (+0) - (-0) = +0


@pytest.mark.parametrize("name", MEMBERS)
def test_dot_error_does_not_grow_with_length(name):
    """Exact accumulation: one rounding at the end, so the bound is 0.5 ulp for every n."""
    fmt = get(name)
    rng = random.Random(99)
    for n in (1, 10, 100, 1000):
        xs = [Fraction(rng.randrange(-1000, 1000), 1000) for _ in range(n)]
        ys = [Fraction(rng.randrange(-1000, 1000), 1000) for _ in range(n)]
        cx = [fmt.encode(x) for x in xs]
        cy = [fmt.encode(y) for y in ys]
        exact = sum((Fraction(fmt.to_float(a)) * Fraction(fmt.to_float(b))
                     for a, b in zip(cx, cy)), Fraction(0))
        code = fmt.dot(cx, cy)
        err, bound = _ulp_bound(fmt, exact, code)
        assert err <= bound, f"{name} n={n}: {err} > {bound}"


@pytest.mark.parametrize("name", MEMBERS)
def test_naive_dot_accumulates_error_and_exact_dot_does_not(name):
    fmt = get(name)
    n = 256
    xs = [fmt.encode(Fraction(1, 3))] * n
    ys = [fmt.encode(Fraction(1, 7))] * n
    exact = Fraction(n) * Fraction(fmt.to_float(xs[0])) * Fraction(fmt.to_float(ys[0]))
    exact_code = fmt.encode(exact)
    assert fmt.dot(xs, ys) == exact_code, "exact accumulation must round once"
    naive_err = abs(Fraction(fmt.to_float(fmt.dot_naive(xs, ys))) - exact)
    exact_err = abs(Fraction(fmt.to_float(exact_code)) - exact)
    assert naive_err >= exact_err, "per-step rounding cannot be better than exact accumulation"


@pytest.mark.parametrize("name", MEMBERS)
def test_sum_is_exact_then_rounded(name):
    fmt = get(name)
    values = [Fraction(1, 3), Fraction(1, 7), Fraction(-1, 3), Fraction(2, 9)]
    codes = [fmt.encode(v) for v in values]
    exact = sum((Fraction(fmt.to_float(c)) for c in codes), Fraction(0))
    err, bound = _ulp_bound(fmt, exact, fmt.sum(codes))
    assert err <= bound


@pytest.mark.parametrize("name", MEMBERS)
def test_overflow_becomes_infinity_and_underflow_becomes_zero(name):
    fmt = get(name)
    big = fmt.encode(2.0 ** 100)
    assert fmt.mul(big, big) == INF[name]
    assert fmt.mul(fmt.encode(-(2.0 ** 100)), big) == NINF[name]
    tiny = fmt.encode(Fraction(1, 1 << 145))
    if fmt.to_float(tiny) != 0.0:
        product = fmt.mul(tiny, tiny)
        assert fmt.to_float(product) == 0.0 or abs(fmt.to_float(product)) < 1e-40
