"""Gorilla-style XOR compression for a stream of 32-bit codes (lossless).

This is the Facebook Gorilla timestamp/value codec, simplified to its core: XOR with the
previous value, then

    '0'                     the value is identical (1 bit)
    '10' + meaningful bits  the same leading/trailing window as last time
    '11' + 5 + 6 + bits     a new window (leading zeros, length, meaningful bits)

It is included as an honest *baseline*: it is the strongest simple lossless codec for slowly
changing telemetry, which is exactly the shape where a numeric format's bit pattern matters.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Result:
    bits: int
    values: int

    @property
    def bits_per_value(self) -> float:
        return self.bits / self.values if self.values else float("nan")


class _BitWriter:
    def __init__(self) -> None:
        self.bits: list[int] = []

    def write(self, value: int, width: int) -> None:
        for i in range(width - 1, -1, -1):
            self.bits.append((value >> i) & 1)

    def __len__(self) -> int:
        return len(self.bits)


def encode(codes: list[int]) -> Result:
    """Compress a list of 32-bit codes; returns the exact bit count."""
    if not codes:
        return Result(0, 0)
    w = _BitWriter()
    prev = 0
    prev_lz = prev_tz = None
    for code in codes:
        code &= 0xFFFFFFFF
        xor = code ^ prev
        if xor == 0:
            w.write(0, 1)
        else:
            lz = 32 - xor.bit_length()
            tz = (xor & -xor).bit_length() - 1
            if prev_lz is not None and lz >= prev_lz and tz >= prev_tz:
                w.write(0b10, 2)
                meaningful = 32 - prev_lz - prev_tz
                w.write(xor >> prev_tz, meaningful)
            else:
                meaningful = 32 - lz - tz
                w.write(0b11, 2)
                w.write(lz, 5)
                w.write(meaningful - 1, 6)
                w.write(xor >> tz, meaningful)
                prev_lz, prev_tz = lz, tz
        prev = code
    return Result(len(w), len(codes))


def decode_bits(bits: list[int], count: int) -> list[int]:
    """Inverse of `encode`, used to prove the codec is lossless in tests."""
    out = []
    prev = 0
    prev_lz = prev_tz = None
    i = 0
    for _ in range(count):
        if bits[i] == 0:
            i += 1
            out.append(prev)
            continue
        if bits[i + 1] == 0:
            i += 2
            meaningful = 32 - prev_lz - prev_tz
            chunk = 0
            for b in bits[i:i + meaningful]:
                chunk = (chunk << 1) | b
            i += meaningful
            value = prev ^ (chunk << prev_tz)
        else:
            i += 2
            lz = 0
            for b in bits[i:i + 5]:
                lz = (lz << 1) | b
            i += 5
            length = 0
            for b in bits[i:i + 6]:
                length = (length << 1) | b
            i += 6
            meaningful = length + 1
            tz = 32 - lz - meaningful
            chunk = 0
            for b in bits[i:i + meaningful]:
                chunk = (chunk << 1) | b
            i += meaningful
            value = prev ^ (chunk << tz)
            prev_lz, prev_tz = lz, tz
        out.append(value)
        prev = value
    return out


def roundtrip(codes: list[int]) -> bool:
    """Encode and decode; True when every code survives."""
    w = _BitWriter()
    prev = 0
    prev_lz = prev_tz = None
    for code in codes:
        code &= 0xFFFFFFFF
        xor = code ^ prev
        if xor == 0:
            w.write(0, 1)
        else:
            lz = 32 - xor.bit_length()
            tz = (xor & -xor).bit_length() - 1
            if prev_lz is not None and lz >= prev_lz and tz >= prev_tz:
                w.write(0b10, 2)
                w.write(xor >> prev_tz, 32 - prev_lz - prev_tz)
            else:
                meaningful = 32 - lz - tz
                w.write(0b11, 2)
                w.write(lz, 5)
                w.write(meaningful - 1, 6)
                w.write(xor >> tz, meaningful)
                prev_lz, prev_tz = lz, tz
        prev = code
    return decode_bits(w.bits, len(codes)) == [c & 0xFFFFFFFF for c in codes]
