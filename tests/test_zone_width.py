"""The zone-width ablation variants must be exactly what they claim to be."""
from fractions import Fraction

import pytest

import modules  # noqa: F401
from benchmarks import datasets
from benchmarks.zone_width import summary
from core import get

ZONES = (5, 6, 7, 8, 9)


def test_n7_is_bit_identical_to_the_release_format():
    a, b = get("a21h14"), get("a21h_n7")
    for x in datasets.market_cents(120) + datasets.adversarial(60):
        assert a.encode(x) == b.encode(x), x
    for code in (0, 1, 0x12345678, 0x49AD7F, 0x7FFFFFFF, 0xFFFFFFFF):
        assert a.decode(code) == b.decode(code)


def test_zone_is_one_power_of_two_per_variant():
    for zone in ZONES:
        assert get(f"a21h_n{zone}").engine.zone == 1 << zone


def test_ring_and_body_bits_still_add_up_to_the_payload():
    for zone in ZONES:
        fmt = get(f"a21h_n{zone}")
        assert fmt.engine.N + fmt.engine.F == 29
        assert fmt.engine.E + fmt.engine.M == 29
        assert fmt.info.bits == 32


def test_wider_zone_buys_absolute_precision_and_costs_relative_precision():
    values = datasets.near_integer(80)
    narrow, wide = get("a21h_n5"), get("a21h_n9")
    narrow_med = sorted(abs(narrow.decode(narrow.encode(x)) - x) for x in values)[len(values) // 2]
    wide_med = sorted(abs(wide.decode(wide.encode(x)) - x) for x in values)[len(values) // 2]
    assert wide_med <= narrow_med

    outside = [Fraction("0.1"), Fraction("0.01"), Fraction("0.999999")]
    for x in outside:
        e_narrow = abs(narrow.decode(narrow.encode(x)) - x) / x
        e_wide = abs(wide.decode(wide.encode(x)) - x) / x
        assert e_wide >= e_narrow


def test_every_variant_is_correctly_rounded():
    for zone in ZONES:
        fmt = get(f"a21h_n{zone}")
        for x in (Fraction(1, 3), Fraction("1.0000001"), Fraction(100) + Fraction(1, 3)):
            got = fmt.decode(fmt.encode(x))
            assert abs(got - x) <= fmt.ulp(x) / 2 + Fraction(1, 1 << 60)


def test_summary_ranks_every_zone():
    from benchmarks.zone_width import run
    import tempfile
    rows = run(__import__("pathlib").Path(tempfile.mkdtemp()), n=40)
    s = summary(rows)
    assert [r["zone_width"] for r in s] == list(ZONES)
    assert all(0 <= r["in_zone_share"] <= 1 for r in s)
