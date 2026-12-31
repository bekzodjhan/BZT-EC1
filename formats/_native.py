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
    if hasattr(lib, "z_add"):
        for symbol in ("z_add", "z_sub", "z_mul", "z_div"):
            fn = getattr(lib, symbol)
            fn.restype = ctypes.c_uint32
            fn.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32]
        lib.z_fma.restype = ctypes.c_uint32
        lib.z_fma.argtypes = [ctypes.c_void_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_uint32]
        lib.z_neg.restype = ctypes.c_uint32
        lib.z_neg.argtypes = [ctypes.c_uint32]
        lib.z_sum.restype = ctypes.c_uint32
        lib.z_sum.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32), ctypes.c_size_t]
        for symbol in ("z_dot", "z_dot_naive"):
            fn = getattr(lib, symbol)
            fn.restype = ctypes.c_uint32
            fn.argtypes = [ctypes.c_void_p, ctypes.POINTER(ctypes.c_uint32),
                           ctypes.POINTER(ctypes.c_uint32), ctypes.c_size_t]
    if hasattr(lib, "z_encode"):
        lib.z_encode.restype = ctypes.c_uint32
        lib.z_encode.argtypes = [ctypes.c_void_p, ctypes.c_double]
        lib.z_decode.restype = ctypes.c_double
        lib.z_decode.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        lib.z_is_canonical.restype = ctypes.c_int
        lib.z_is_canonical.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    _lib = lib
    return lib


def encode(value: float) -> int:
    lib = _load()
    return int(lib.bf_encode_v14(_fmt, float(value)))


def decode(code: int) -> float:
    lib = _load()
    return float(lib.bf_decode_v14(_fmt, int(code) & 0xFFFFFFFF))


_Z_FIELDS = ("BZT_Z4", "BZT_Z16", "BZT_Z64", "BZT_Z128")


_z_cache: dict[str, ctypes.c_void_p] = {}


def _z_fmt(name: str) -> ctypes.c_void_p:
    """Layout pointer, cached: a per-call symbol lookup would show up in the timings."""
    cached = _z_cache.get(name)
    if cached is not None:
        return cached
    lib = _load()
    symbol = f"BZT_Z{name[1:].upper()}"
    if symbol not in _Z_FIELDS:
        raise KeyError(f"{name} has no native layout (have {', '.join(_Z_FIELDS)})")
    ptr = ctypes.cast(ctypes.pointer(ctypes.c_void_p.in_dll(lib, symbol)), ctypes.c_void_p)
    _z_cache[name] = ptr
    return ptr


def z_encode(name: str, value: float) -> int:
    return int(_load().z_encode(_z_fmt(name), float(value)))


def z_decode(name: str, code: int) -> float:
    return float(_load().z_decode(_z_fmt(name), int(code) & 0xFFFFFFFF))


def z_is_canonical(name: str, code: int) -> bool:
    return bool(_load().z_is_canonical(_z_fmt(name), int(code) & 0xFFFFFFFF))


U32 = ctypes.c_uint32


def _codes(values) -> "ctypes.Array":
    return (U32 * len(values))(*[int(v) & 0xFFFFFFFF for v in values])


def z_arithmetic(name: str, op: str, a: int, b: int) -> int:
    """op in {"add", "sub", "mul", "div"}"""
    return int(getattr(_load(), f"z_{op}")(_z_fmt(name), int(a) & 0xFFFFFFFF, int(b) & 0xFFFFFFFF))


def z_fma(name: str, a: int, b: int, c: int) -> int:
    return int(_load().z_fma(_z_fmt(name), int(a) & 0xFFFFFFFF, int(b) & 0xFFFFFFFF,
                             int(c) & 0xFFFFFFFF))


def z_sum(name: str, codes) -> int:
    arr = _codes(codes)
    return int(_load().z_sum(_z_fmt(name), arr, len(codes)))


def z_dot(name: str, xs, ys, naive: bool = False) -> int:
    ax, ay = _codes(xs), _codes(ys)
    fn = _load().z_dot_naive if naive else _load().z_dot
    return int(fn(_z_fmt(name), ax, ay, len(xs)))
