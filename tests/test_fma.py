"""fma — what it is for, and whether it earns its place.

`dot` rounds once over the whole sum, so for accumulation it is strictly stronger than any per-step
op. fma exists for the case where the 768-bit exact accumulator is not affordable: a loop that has
to round every step. There, one rounding instead of two halves the error, and that is measurable:

    |fma(a,b,c) - exact|  <= 0.5 ulp   always (correctly rounded)
    |add(mul(a,b), c) - exact| <= 1 ulp, and it actually exceeds 0.5 ulp often

The second bound is not a formality: the test below counts how often mul-then-add is worse than
0.5 ulp on random triples, because that count is the only reason to define the op.
"""
import random
from fractions import Fraction

import pytest

import modules  # noqa: F401
from core import get

MEMBERS = ("z4", "z16", "z64", "z128")
RNG = random.Random(31)


def _exact(fmt, a, b, c):
    va, vb, vc = fmt.decode(a), fmt.decode(b), fmt.decode(c)
    if isinstance(va, str) or isinstance(vb, str) or isinstance(vc, str):
        return None
    return Fraction(va) * Fraction(vb) + Fraction(vc)


@pytest.mark.parametrize("name", MEMBERS)
def test_fma_is_correctly_rounded(name):
    fmt = get(name)
    checked = 0
    for _ in range(2000):
        a = fmt.encode(RNG.gauss(0, 1) * 10.0 ** RNG.randint(-8, 8))
        b = fmt.encode(RNG.gauss(0, 1) * 10.0 ** RNG.randint(-8, 8))
        c = fmt.encode(RNG.gauss(0, 1) * 10.0 ** RNG.randint(-8, 8))
        exact = _exact(fmt, a, b, c)
        if exact is None:
            continue
        result = fmt.fma(a, b, c)
        got = fmt.to_float(result)
        if got in (float("inf"), float("-inf")):
            continue
        error = abs(Fraction(got) - exact)
        assert error <= fmt.ulp(got) / 2, (name, a, b, c, float(error))
        checked += 1
    assert checked > 1000, f"only {checked} finite triples checked"


def _compare(fmt, a, b, c):
    """(two_step_error, fma_error) or None when the triple is not usable."""
    va, vb, vc = fmt.decode(a), fmt.decode(b), fmt.decode(c)
    if isinstance(va, str) or isinstance(vb, str) or isinstance(vc, str):
        return None
    exact = Fraction(va) * Fraction(vb) + Fraction(vc)
    two_step = fmt.to_float(fmt.add(fmt.mul(a, b), c))
    one_step = fmt.to_float(fmt.fma(a, b, c))
    if two_step in (float("inf"), float("-inf")):
        return None
    return abs(Fraction(two_step) - exact), abs(Fraction(one_step) - exact)


@pytest.mark.parametrize("name", MEMBERS)
def test_fma_is_never_worse_than_two_steps(name):
    """Random wide triples: the two-step path is worse on a minority, and never better."""
    fmt = get(name)
    worse = better = same = 0
    for _ in range(2000):
        a = fmt.encode(RNG.gauss(0, 1) * 10.0 ** RNG.randint(-6, 6))
        b = fmt.encode(RNG.gauss(0, 1) * 10.0 ** RNG.randint(-6, 6))
        c = fmt.encode(RNG.gauss(0, 1) * 10.0 ** RNG.randint(-6, 6))
        pair = _compare(fmt, a, b, c)
        if pair is None:
            continue
        if pair[0] > pair[1]:
            worse += 1
        elif pair[0] < pair[1]:
            better += 1
        else:
            same += 1
    assert better == 0, f"{name}: mul-then-add beat fma {better} times"
    assert worse > 0, f"{name}: fma never helped on 2000 wide triples"
    # measured on z128: 211 of 2000 (10.6%) worse, 0 better, 1789 identical
    assert same > worse


@pytest.mark.parametrize("name", MEMBERS)
def test_fma_wins_when_the_sum_cancels(name):
    """The case that motivates the op: c cancels the product, so two roundings compound."""
    fmt = get(name)
    worse = better = same = 0
    for _ in range(2000):
        a = fmt.encode(RNG.gauss(0, 1))
        b = fmt.encode(RNG.gauss(0, 1))
        va, vb = fmt.decode(a), fmt.decode(b)
        if isinstance(va, str) or isinstance(vb, str):
            continue
        product = Fraction(va) * Fraction(vb)
        perturbation = Fraction(1) + Fraction(RNG.randint(-1000, 1000), 10 ** 7)
        c = fmt.encode(float(-product * perturbation))
        pair = _compare(fmt, a, b, c)
        if pair is None:
            continue
        if pair[0] > pair[1]:
            worse += 1
        elif pair[0] < pair[1]:
            better += 1
        else:
            same += 1
    assert better == 0
    # measured: z64/z128 2000 of 2000 worse, z4/z16 1999 of 2000 (one exact result in both paths)
    assert worse >= 1900, f"{name}: only {worse} of {worse + same} worse"


@pytest.mark.parametrize("name", MEMBERS)
def test_fma_specials(name):
    fmt = get(name)
    inf = fmt.encode(float("inf"))
    ninf = fmt.encode(float("-inf"))
    zero, nzero = fmt.encode(0.0), fmt.encode(-0.0)
    one, nan = fmt.encode(1.0), 0x60000000
    assert fmt.decode(fmt.fma(inf, zero, one)) == "nan"          # inf * 0
    assert fmt.decode(fmt.fma(zero, ninf, one)) == "nan"
    assert fmt.decode(fmt.fma(inf, one, ninf)) == "nan"          # inf - inf
    assert fmt.decode(fmt.fma(inf, one, inf)) == "inf"
    assert fmt.decode(fmt.fma(ninf, one, one)) == "-inf"
    assert fmt.decode(fmt.fma(nan, one, one)) == "nan"
    assert fmt.fma(one, one, nan) == nan
    assert fmt.fma(nzero, one, nzero) == nzero                  # -0 * 1 + -0 = -0
    assert fmt.fma(nzero, one, zero) == zero                    # the only case that keeps the sign
    assert fmt.fma(one, one, fmt.encode(-1.0)) == zero


@pytest.mark.parametrize("name", MEMBERS)
def test_c_fma_matches_python(name):
    native = pytest.importorskip("formats._native")
    if not native.available() or not hasattr(native._load(), "z_fma"):
        pytest.skip("no C fma")
    fmt = get(name)
    for _ in range(600):
        a = RNG.getrandbits(32) & 0xFFFFFFFF
        b = RNG.getrandbits(32) & 0xFFFFFFFF
        c = RNG.getrandbits(32) & 0xFFFFFFFF
        assert native.z_fma(name, a, b, c) == fmt.fma(a, b, c), (name, hex(a), hex(b), hex(c))
    inf = fmt.encode(float("inf"))
    specials = [0, 0x80000000, inf, fmt.encode(float("-inf")), 0x60000000, fmt.encode(1.0)]
    for a in specials:
        for b in specials:
            for c in specials:
                assert native.z_fma(name, a, b, c) == fmt.fma(a, b, c), (name, hex(a), hex(b), hex(c))


@pytest.mark.parametrize("name", MEMBERS)
def test_fma_does_not_fix_accumulation_which_is_the_point(name):
    """fma removes the product rounding, not the accumulator rounding.

    In a 2,000-step loop onto a lead value the two-step and fma totals are identical to the last
    bit, while rounding once at the end is 63x closer to the exact total. This is the measured answer
    to "should fma be the accumulation path": no — `sum`/`dot` is. It is asserted, not narrated, so
    a future change that quietly makes fma the recommended path fails here.
    """
    import random as _random

    fmt = get(name)
    rng = _random.Random(77)
    steps = 2000
    lead = fmt.encode(1.0e3)
    pairs = [(fmt.encode(rng.gauss(0, 1)), fmt.encode(rng.gauss(0, 0.02))) for _ in range(steps)]
    exact = Fraction(1.0e3)
    for ca, cb in pairs:
        va, vb = fmt.decode(ca), fmt.decode(cb)
        if isinstance(va, str) or isinstance(vb, str):
            return
        exact += Fraction(va) * Fraction(vb)

    two_step = lead
    for ca, cb in pairs:
        two_step = fmt.add(fmt.mul(ca, cb), two_step)
    fused = lead
    for ca, cb in pairs:
        fused = fmt.fma(ca, cb, fused)
    once = fmt.sum([lead] + [fmt.mul(ca, cb) for ca, cb in pairs])

    assert fused == two_step, f"{name}: fma and mul-then-add diverged in a plain accumulation"
    error_two = abs(Fraction(fmt.to_float(two_step)) - exact)
    error_once = abs(Fraction(fmt.to_float(once)) - exact)
    # Measured at 2,000 steps on all four members and written to
    # results/fma_accumulation.csv: 63.4x .. 63.6x. The bound used to be 20x, a third of
    # what three documents claim, so a regression from 63x to 21x passed. Assert the
    # measurement.
    assert error_once < error_two / 50, (name, float(error_two), float(error_once))
