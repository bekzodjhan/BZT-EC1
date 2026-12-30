"""The independent decoder must agree with the engine on every code sampled.

`modules/numeric/independent.py` is written from `docs/FORMAT_SPEC.md` and imports nothing from the
engine, so a disagreement means the spec is ambiguous or one implementation is wrong. Both were
true when this test was first written:

* the spec called the integer part of a ring payload "5 bits" when it is 7 (`N`), which made the
  bit split underivable;
* the one-class-bit formats had no normative section at all;
* `n = 0` in a ring class decodes to `u(r)` in `a21h14` and to `0` in `a21h1*`.

The spec now states all three, and the divergence is locked below instead of being silently fixed
(unifying it changes the value set, so it belongs in a version bump).
"""
from __future__ import annotations

import random

import pytest

import modules  # noqa: F401
from core import get
from core.format import to_fraction
from modules.numeric import independent as ind

SAMPLES = 20_000

BOUNDARY = {
    "a21h14": (0x00000000, 0x80000000, 0x20000000, 0xA0000000, 0x20000001, 0x5F7FFFFF,
               0x3FE00000, 0xBFE00000, 0x7FFFFFFF, 0xFFFFFFFF, 0x1FFFFFFF, 0x3FDFFFFF),
    "a21h14_n9": (0x00000000, 0x80000000, 0x20000000, 0xA0000000, 0x3FFFFFFF,
                  0x7FFFFFFF, 0xFFFFFFFF),
    "a21h1h": (0x00000000, 0x80000000, 0x3F800000, 0x3FFFFFFF, 0x7FFFFFFF, 0xFFFFFFFF,
               0xC0000000),
    "a21h1u": (0x00000000, 0x80000000, 0x3F800000, 0x3FFFFFFF, 0x7FFFFFFF, 0xFFFFFFFF,
               0xC0000000),
    "p24": (0x00000000, 0x80000000, 0x00000001, 0x007FFFFF, 0x00800000, 0x7F7FFFFF,
            0x7F800000, 0xFF800000, 0x7FC00000, 0xFFFFFFFF),
}


def _same(a, b) -> bool:
    if isinstance(a, str) or isinstance(b, str):
        return a == b
    return to_fraction(a) == to_fraction(b)


@pytest.mark.parametrize("name", sorted(ind.DECODERS))
def test_random_codes_agree(name):
    fmt, dec = get(name), ind.DECODERS[name]
    rng = random.Random(f"ind-{name}")
    bad = [(hex(c), fmt.decode(c), dec(c)) for c in (rng.getrandbits(32)
                                                     for _ in range(SAMPLES))
           if not _same(fmt.decode(c), dec(c))]
    assert not bad, f"{len(bad)} disagreements, first: {bad[0]}"


@pytest.mark.parametrize("name", sorted(ind.DECODERS))
def test_boundary_codes_agree(name):
    fmt, dec = get(name), ind.DECODERS[name]
    bad = [(hex(c), fmt.decode(c), dec(c)) for c in BOUNDARY[name]
           if not _same(fmt.decode(c), dec(c))]
    assert not bad, bad


def test_the_decoders_cover_the_claimed_formats():
    for name in ("a21h14", "a21h14_n9", "a21h1h", "a21h1u", "p24"):
        assert name in ind.DECODERS


def test_spec_states_the_n_zero_divergence():
    """Two members of one family give a reserved ring code two meanings; the spec says so."""
    two_bit = get("a21h14")
    one_bit = get("a21h1h")
    code_two = 0x000000 | 0x003FFFFF            # class 00 (hull), n = 0, r = all ones
    code_one = (1 << 30) | 0x000001             # class 1 (ring),  n = 0, r = 1
    assert to_fraction(two_bit.decode(code_two)) > 0
    assert one_bit.decode(code_one) == 0
