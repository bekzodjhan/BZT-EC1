"""The independent encoder must choose the engine's code, including on exact ties.

`test_independent_decoder.py` checks "what does this code mean". This file checks the other half:
"which code does this value get" — canonicality, the BODY-vs-ring choice, and the tie-break
(nearest, then lowest class rank, then even payload LSB).

The tie cases are built by hand: take two neighbours that decode to exact values, average them, and
the midpoint is an exact `Fraction` whose two nearest codes are equidistant. That is the only place
where a wrong tie-break shows up, and random sampling almost never lands there.
"""
from __future__ import annotations

import random
from fractions import Fraction

import pytest

import modules  # noqa: F401
from core import get
from core.format import to_fraction
from modules.numeric.independent_encode import encoder_for

FORMATS = ("a21h14", "a21h14_n9", "a21h1h", "a21h1u")
RING = {"a21h14": (22, 2), "a21h14_n9": (20, 2), "a21h1h": (23, 1), "a21h1u": (23, 1)}


def _values(fmt, count: int = 120):
    rng = random.Random("indep-enc-" + fmt.name)
    for _ in range(count):
        k = rng.randrange(6)
        if k == 0:
            yield Fraction(rng.randrange(1, 127)) + Fraction(rng.getrandbits(28),
                                                          1 << rng.randrange(1, 50))
        elif k == 1:
            yield Fraction(rng.randrange(1, 127)) + Fraction(1, rng.randrange(2**20, 2**49))
        elif k == 2:
            yield Fraction(rng.randrange(2, 127)) - Fraction(1, rng.randrange(2**20, 2**49))
        elif k == 3:
            yield Fraction(rng.randrange(1, 10**3), rng.randrange(1, 10**3))
        elif k == 4:
            yield Fraction(rng.randrange(-127, 127), rng.randrange(1, 64))
        else:
            yield Fraction(rng.randrange(-2**20, 2**20), 1 << rng.randrange(0, 30))


@pytest.mark.parametrize("name", FORMATS)
def test_encoder_matches_engine(name):
    fmt, enc = get(name), encoder_for(get(name))
    bad = []
    for x in _values(fmt):
        got, want = enc.encode(x), fmt.encode(x)
        if got != want:
            bad.append((str(x), f"{got:#010x}", f"{want:#010x}"))
    assert not bad, bad[:5]


@pytest.mark.parametrize("name", FORMATS)
def test_tie_break_on_exact_midpoints(name):
    """Midpoint of two neighbours: nearest is a tie, so class rank and LSB decide."""
    fmt, enc = get(name), encoder_for(get(name))
    shift, class_bits = RING[name]
    base = (0 if class_bits == 2 else 1) << (31 - class_bits)
    rng = random.Random("ties-" + name)
    bad = []
    for _ in range(40):
        n = rng.randrange(1, 40)
        r = rng.randrange(0, (1 << shift) - 2)
        lo = fmt.decode(base | (n << shift) | r)
        hi = fmt.decode(base | (n << shift) | (r + 1))
        if isinstance(lo, str) or isinstance(hi, str):
            continue
        mid = (to_fraction(lo) + to_fraction(hi)) / 2
        got, want = enc.encode(mid), fmt.encode(mid)
        if got != want:
            bad.append((str(mid), f"{got:#010x}", f"{want:#010x}"))
    assert not bad, bad[:5]


@pytest.mark.parametrize("name", FORMATS)
def test_specials_and_extremes(name):
    fmt, enc = get(name), encoder_for(get(name))
    two = Fraction(2)
    cases = {
        "0": 0, "-0": 0,
        "min subnormal": two ** (1 - 127 - (21 if name == "a21h14" else 19 if name.endswith("n9") else 22)),
    }
    for label, x in cases.items():
        if label == "-0":
            continue
        assert enc.encode(x) == fmt.encode(x), label
    assert enc.encode("-0") == fmt.encode("-0"), "signed zero"
    assert enc.encode(two ** 2000) == fmt.encode(two ** 2000), "overflow -> inf"
    assert enc.encode(two ** -2000) == fmt.encode(two ** -2000), "underflow -> +0"
    assert enc.encode(Fraction(127, 1)) == fmt.encode(Fraction(127)), "top of zone"
    assert enc.encode(Fraction(128)) == fmt.encode(Fraction(128)), "just outside the zone"
