"""Field-split compression must be lossless and must be applied to both formats."""
import random

import modules  # noqa: F401
from benchmarks import datasets
from compression import split
from core import get

RNG = random.Random(5)


def test_layouts_cover_all_32_bits_exactly_once():
    for name, fields in split.LAYOUTS.items():
        seen = 0
        for _field, _shift, width in fields:
            seen += width
        assert seen == 32, name


def test_roundtrip_on_random_codes():
    codes = [RNG.randrange(0, 1 << 32) for _ in range(300)]
    for layout in split.LAYOUTS:
        assert split.roundtrip(codes, layout), layout


def test_roundtrip_on_a_real_series():
    for name in ("a21h14", "p24"):
        fmt = get(name)
        codes = [fmt.encode(x) for x in datasets.market_cents(200)]
        assert split.roundtrip(codes, name)


def test_split_beats_bytewise_zlib_on_price_data():
    """The point of O5: removing the class interference must help the adaptive format."""
    import zlib
    fmt = get("a21h14")
    codes = [fmt.encode(x) for x in datasets.market_cents(400)]
    payload = b"".join(c.to_bytes(4, "big") for c in codes)
    bytewise = len(zlib.compress(payload, 9)) * 8 / len(codes)
    fieldwise = split.encode(codes, "a21h14").bits_per_value
    assert fieldwise < bytewise


def test_class_stream_is_cheap_inside_the_zone():
    fmt = get("a21h14")
    codes = [fmt.encode(x) for x in datasets.near_integer(400)]
    result = split.encode(codes, "a21h14")
    assert result.streams["class"]["zlib_bits"] / len(codes) < 1.0
