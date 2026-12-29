"""The compression baselines must be lossless when they claim to be."""
import random
import zlib

import modules  # noqa: F401
from benchmarks import datasets
from compression import bfp, gorilla
from core import get
from fractions import Fraction

RNG = random.Random(3)


def test_gorilla_roundtrip_random_codes():
    codes = [RNG.randrange(0, 1 << 32) for _ in range(500)]
    assert gorilla.roundtrip(codes)


def test_gorilla_roundtrip_on_a_real_series():
    fmt = get("a21h14")
    codes = [fmt.encode(x) for x in datasets.telemetry(200)]
    assert gorilla.roundtrip(codes)


def test_constant_series_costs_about_one_bit_per_value():
    """The first value costs a full window (33 bits); every repeat costs one bit."""
    result = gorilla.encode([7] * 1000)
    assert result.bits == 16 + 999          # one 16-bit window, then one bit per repeat
    assert result.bits_per_value < 1.05


def test_gorilla_beats_raw_on_slowly_changing_integers():
    codes = [1000 + i // 50 for i in range(600)]
    assert gorilla.encode(codes).bits_per_value < 8.0


def test_gorilla_does_not_beat_raw_on_a_noisy_float_series():
    """Negative result, kept on purpose: XOR coding loses on noisy low-order mantissa bits."""
    fmt = get("p24")
    codes = [fmt.encode(x) for x in datasets.telemetry(300)]
    result = gorilla.encode(codes)
    assert result.bits_per_value > 32.0
    assert result.bits_per_value < 40.0


def test_zlib_shrinks_a_constant_series():
    payload = b"".join((7).to_bytes(4, "big") for _ in range(500))
    assert len(zlib.compress(payload, 9)) * 8 / 500 < 4


def test_bfp_error_is_bounded_by_the_block_step():
    """The step comes from the block peak, not from the value: that is the whole trade-off."""
    values = datasets.market_cents(64)
    quantized, bits = bfp.quantize_block(values, block=16, mantissa_bits=8)
    assert len(quantized) == len(values)
    assert bits == 8 + 1 + 8 / 16
    for start in range(0, len(values), 16):
        block = values[start:start + 16]
        peak = max(abs(v) for v in block)
        for q, v in zip(quantized[start:start + 16], block):
            assert abs(q - v) <= peak * Fraction(1, 1 << 8)


def test_bfp_exact_when_every_value_is_a_multiple_of_the_step():
    values = [Fraction(2) ** k for k in range(-3, 6)]
    quantized, _ = bfp.quantize_block(values, block=16, mantissa_bits=8)
    assert quantized == values


def test_bfp_flushes_values_below_the_block_step():
    values = [Fraction(2) ** 20, Fraction(1, 1 << 20)]
    quantized, _ = bfp.quantize_block(values, block=16, mantissa_bits=8)
    assert quantized[1] == 0
