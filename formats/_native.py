"""Native (C) path for the A21H format, loaded through ctypes.

The library is built from `csrc/` (`make -C csrc libbzt.so`) and is ported from
BZT-CE32-bit21-bit24 v1.4.0 (commit `4c8f8d4`). The Python implementation stays the source of
truth: this path exists to measure speed and to prove that a second implementation agrees bit
for bit (`tests/test_native_parity.py`).

If the library is not built, `available()` returns False and callers must fall back to Python.
No silent fallback: `encode()` raises `NativeUnavailable` so a benchmark cannot accidentally
report native numbers it did not measure.
"""
from __future__ import annotations

import ctypes
import pathlib

from core import BztError

LIB_PATH = pathlib.Path(__file__).resolve().parents[1] / "csrc" / "libbzt.so"


class NativeUnavailable(BztError):
    """The native library is not built on this machine."""


_lib = None
_fmt = None


def available() -> bool:
    return LIB_PATH.exists()


def _load():
    global _lib, _fmt
    if _lib is not None:
        return _lib
    if not available():
        raise NativeUnavailable(f"{LIB_PATH} is missing; run `make -C csrc libbzt.so`")
    lib = ctypes.CDLL(str(LIB_PATH))
    lib.bf_encode_v14.restype = ctypes.c_uint32
    lib.bf_encode_v14.argtypes = [ctypes.c_void_p, ctypes.c_double]
    lib.bf_decode_v14.restype = ctypes.c_double
    lib.bf_decode_v14.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    _fmt = ctypes.cast(ctypes.pointer(ctypes.c_void_p.in_dll(lib, "BZT_A21H")),
                       ctypes.c_void_p)
    _lib = lib
    return lib


def encode(value: float) -> int:
    lib = _load()
    return int(lib.bf_encode_v14(_fmt, float(value)))


def decode(code: int) -> float:
    lib = _load()
    return float(lib.bf_decode_v14(_fmt, int(code) & 0xFFFFFFFF))
