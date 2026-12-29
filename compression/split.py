"""Field-split compression: separate the class/exponent/payload streams, then compress each.

Why this exists: A21H codes compress *worse* than binary32 under a generic byte codec (F-EC1-09)
because the 2-bit class field shifts every following field. Splitting the word into its fields
removes that interference, and the class stream of an in-zone series is almost constant. This is
opportunity O5; it is measured, not asserted.

The same treatment is applied to binary32 (exponent / mantissa / sign), so the comparison is
"field split + zlib" against "field split + zlib", not a trick played on one side only.
"""
from __future__ import annotations

import zlib
from dataclasses import dataclass

LAYOUTS = {
    # name: ((field, shift, width), ...) covering all 32 bits exactly once
    "a21h14": (("sign", 31, 1), ("class", 29, 2), ("exponent", 21, 8), ("payload", 0, 21)),
    "p24": (("sign", 31, 1), ("exponent", 23, 8), ("mantissa", 0, 23)),
}


@dataclass
class Result:
    bits: int
    values: int
    streams: dict

    @property
    def bits_per_value(self) -> float:
        return self.bits / self.values if self.values else float("nan")


def _pack_field(values: list[int], width: int) -> bytes:
    """Bit-pack a field into bytes, most significant bit first."""
    out = bytearray()
    acc = 0
    used = 0
    for v in values:
        acc = (acc << width) | (v & ((1 << width) - 1))
        used += width
        while used >= 8:
            used -= 8
            out.append((acc >> used) & 0xFF)
    if used:
        out.append((acc << (8 - used)) & 0xFF)
    return bytes(out)


def encode(codes: list[int], layout: str = "a21h14", level: int = 9) -> Result:
    if layout not in LAYOUTS:
        raise KeyError(f"unknown layout {layout!r}; known: {', '.join(sorted(LAYOUTS))}")
    fields = LAYOUTS[layout]
    streams, total = {}, 0
    for name, shift, width in fields:
        packed = _pack_field([(c >> shift) for c in codes], width)
        compressed = zlib.compress(packed, level)
        streams[name] = {"raw_bits": len(packed) * 8, "zlib_bits": len(compressed) * 8}
        total += len(compressed) * 8
    return Result(total, len(codes), streams)


def decode(codes: list[int], layout: str = "a21h14") -> list[int]:
    """Reassemble codes from the field values (used to prove the split is lossless)."""
    fields = LAYOUTS[layout]
    rebuilt = [0] * len(codes)
    for name, shift, width in fields:
        for i, c in enumerate(codes):
            rebuilt[i] |= ((c >> shift) & ((1 << width) - 1)) << shift
    return rebuilt


def roundtrip(codes: list[int], layout: str = "a21h14") -> bool:
    return decode(codes, layout) == [c & 0xFFFFFFFF for c in codes]
