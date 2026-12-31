"""BZT log-grid codec: the relative guarantee, the escape hatch, and determinism."""
from fractions import Fraction
import math
import random

import pytest

from compression import loggrid

EPS = Fraction(1, 256)
RNG = random.Random(20261231)


def _sample(n=4000):
    vals = []
    for _ in range(n):
        kind = RNG.random()
        if kind < 0.5:
            vals.append(math.copysign(2.0 ** RNG.uniform(-20, 20), RNG.random() - 0.5))
        elif kind < 0.8:
            vals.append(RNG.randint(1, 10 ** 6) + RNG.choice([0.0, 0.25, 0.5, 0.75]))
        else:
            vals.append(RNG.uniform(-1, 1))
    return vals


def test_roundtrip_respects_the_bound_exactly():
    vals = _sample()
    bad, worst = loggrid.verify(vals, EPS)
    assert bad == 0, f"{bad} values breached eps=1/256"
    assert worst <= float(EPS)


@pytest.mark.parametrize("eps", [Fraction(1, 16), Fraction(1, 64), Fraction(1, 1024)])
def test_bound_at_several_epsilons(eps):
    vals = _sample(1500)
    bad, worst = loggrid.verify(vals, eps)
    assert bad == 0
    assert worst <= float(eps)


def test_zeros_negatives_and_signs():
    """Zero must decode exactly; every non-zero value must honour the bound, not equal itself."""
    vals = [0.0, -0.0, 1.0, -1.0, 1e-9, -1e-9, 1e12, -1e12]
    res = loggrid.encode(vals, EPS)
    back = loggrid.decode(res.blob)
    assert back[0] == 0.0 and back[1] == 0.0
    for x, d in zip(vals, back):
        if x:
            assert abs(d - x) <= float(EPS) * abs(x) * (1 + 1e-12)
            assert (d < 0) == (x < 0) or x == 0


def test_values_below_the_codebook_base_stay_bounded():
    # 2^-30 is the base; anything smaller must still honour the bound or use the escape hatch
    vals = [2.0 ** -31, 2.0 ** -40, -2.0 ** -35]
    bad, _ = loggrid.verify(vals, EPS)
    assert bad == 0


def test_empty_input():
    res = loggrid.encode([], EPS)
    assert res.count == 0 and res.exceptions == 0
    assert loggrid.decode(res.blob) == []


def test_deterministic_bytes():
    vals = _sample(500)
    a = loggrid.encode(vals, EPS).blob
    b = loggrid.encode(vals, EPS).blob
    assert a == b


def test_container_is_self_describing_and_rejects_garbage():
    res = loggrid.encode([1.0, 2.0], EPS)
    assert res.blob.startswith(loggrid.MAGIC)
    back = loggrid.decode(res.blob)
    assert len(back) == 2
    for x, d in zip([1.0, 2.0], back):
        assert abs(d - x) <= float(EPS) * abs(x) * (1 + 1e-12)
    with pytest.raises(ValueError):
        loggrid.decode(b"not-a-container")


def test_eps_must_be_a_negative_power_of_two():
    with pytest.raises(ValueError):
        loggrid.encode([1.0], Fraction(3, 10))


def test_escape_hatch_counter_is_reported():
    res = loggrid.encode(_sample(500), EPS)
    assert res.exceptions >= 0
    assert res.bytes_per_value > 0
