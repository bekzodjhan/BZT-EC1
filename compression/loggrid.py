"""BZT log-grid codec: error-bounded compression with a provable relative guarantee.

The codebook is the one implied by the service-vector identity (`docs/BZT_COMPRESSION.md`):
levels are log-uniform, ``x_k = x0 * (1 + 2*eps)^k``, so an octave holds ``ln2/(2*eps)`` levels
instead of ``1/(2*eps)``. An octave is therefore 0.5288 bits cheaper than a per-octave uniform
grid — measured, not assumed (`PHASE10_RESULTS.md`, D-02/D-03).

Guarantee, for every value ``x`` in the input:

    |decode(encode(x)) - x| <= eps * |x|

The guarantee is *checked exactly* at encode time (the residual is compared as a rational against
the float pair). A value that would breach it — which requires the residual to sit within 2^-53
relative of the bound — is stored verbatim as an escape hatch, so the guarantee holds for **all**
inputs, not only for the sampled ones.

The container is self-describing: ``BZLG1`` magic, the bound as a negative power of two, the
codebook base exponent, the value count and the escape-hatch count.
"""
from __future__ import annotations

import lzma
import math
import struct
from dataclasses import dataclass
from fractions import Fraction

MAGIC = b"BZLG1"
VERSION = 1
DEFAULT_X0_EXP = -30          # codebook base 2^-30; covers every magnitude down to ~9.3e-10


@dataclass(frozen=True)
class Result:
    """What `encode` produced, in the units the benchmark protocol asks for."""

    blob: bytes
    eps: Fraction
    count: int
    exceptions: int

    @property
    def bytes_per_value(self) -> float:
        return len(self.blob) / self.count if self.count else 0.0


def _step(eps: Fraction) -> float:
    return 1.0 + 2.0 * float(eps)


def _varint(out: bytearray, k: int) -> None:
    if k < 0:
        raise ValueError("varint input must be non-negative")
    while True:
        b = k & 0x7F
        k >>= 7
        if k:
            out.append(b | 0x80)
        else:
            out.append(b)
            return


def _read_varints(buf: bytes, count: int) -> list[int]:
    out: list[int] = []
    k = 0
    shift = 0
    for byte in buf:
        k |= (byte & 0x7F) << shift
        if byte & 0x80:
            shift += 7
        else:
            out.append(k)
            if len(out) == count:
                return out
            k = 0
            shift = 0
    if len(out) != count:
        raise ValueError(f"truncated stream: {len(out)} of {count} values")
    return out


def quantize(values, eps: Fraction, x0_exp: int = DEFAULT_X0_EXP):
    """Map values to (index, exact decoded value) pairs; index 0 means 'escape hatch'.

    The nearest level is chosen in double, then corrected by comparing the residual *exactly*
    against ``eps*|x|``. The correction loop is what makes the guarantee exact rather than
    approximate.
    """
    eps = Fraction(eps)
    if eps <= 0:
        raise ValueError("eps must be positive")
    step = _step(eps)
    logstep = math.log(step)
    x0 = 2.0 ** x0_exp
    out: list[tuple[int, float]] = []
    for v in values:
        x = float(v)
        if x == 0.0:
            out.append((1, 0.0))                       # code 1 is exact zero
            continue
        a = abs(x)
        k = 0 if a < x0 else int(round(math.log(a / x0) / logstep))
        best = None
        for kk in (k - 1, k, k + 1, k + 2):
            if kk < 0:
                continue
            val = math.copysign(x0 * step ** kk, x)
            err = abs(Fraction(val) - Fraction(x))
            if best is None or err < best[0]:
                best = (err, kk, val)
        err, kk, val = best
        if err > eps * abs(Fraction(x)):
            out.append((0, x))                          # escape hatch: verbatim
        else:
            out.append((((kk << 1) + (1 if x < 0 else 0)) + 2, val))   # k=0 -> code 2
    return out


def encode(values, eps: Fraction, x0_exp: int = DEFAULT_X0_EXP) -> Result:
    """Encode a sequence of numbers under the relative bound ``eps``."""
    pairs = quantize(values, eps, x0_exp)
    eps = Fraction(eps)
    if eps.numerator != 1:
        raise ValueError("eps must be 1/2^k so the header can store it exactly")
    eps_exp = eps.denominator.bit_length() - 1
    idx: list[int] = []
    exc: list[float] = []
    for code, val in pairs:
        idx.append(code)
        if code == 0:
            exc.append(val)
    body = bytearray()
    for c in idx:
        _varint(body, c)
    for v in exc:
        body += struct.pack("<d", v)
    head = MAGIC + bytes([VERSION, eps_exp]) + struct.pack("<b", x0_exp) + \
        struct.pack("<Q", len(idx)) + struct.pack("<Q", len(exc))
    return Result(blob=head + lzma.compress(bytes(body), preset=9), eps=eps,
                  count=len(idx), exceptions=len(exc))


def decode(blob: bytes) -> list[float]:
    """Reconstruct the values. Raises ValueError on a malformed container."""
    if len(blob) < 24 or not blob.startswith(MAGIC):
        raise ValueError("not a BZLG1 container")
    pos = len(MAGIC)
    version, eps_exp = blob[pos], blob[pos + 1]
    if version != VERSION:
        raise ValueError(f"unsupported version {version}")
    pos += 2
    x0_exp = struct.unpack_from("<b", blob, pos)[0]
    pos += 1
    count = struct.unpack_from("<Q", blob, pos)[0]
    pos += 8
    nexc = struct.unpack_from("<Q", blob, pos)[0]
    pos += 8
    body = lzma.decompress(blob[pos:])
    step = 1.0 + 2.0 * (2.0 ** -eps_exp)
    x0 = 2.0 ** x0_exp
    codes = _read_varints(body, count)
    exc = body[len(body) - 8 * nexc:] if nexc else b""
    out: list[float] = []
    ei = 0
    for c in codes:
        if c == 0:
            out.append(struct.unpack_from("<d", exc, 8 * ei)[0])
            ei += 1
            continue
        if c == 1:
            out.append(0.0)
            continue
        z = c - 2
        k, sign = z >> 1, z & 1
        val = x0 * step ** k
        out.append(-val if sign else val)
    return out


def verify(values, eps: Fraction) -> tuple[int, float]:
    """Round-trip and check the guarantee exactly. Returns (violations, max relative error)."""
    res = encode(values, eps)
    back = decode(res.blob)
    worst = 0.0
    bad = 0
    for x, d in zip(values, back):
        fx = float(x)
        if fx == 0.0:
            continue
        r = abs(Fraction(d) - Fraction(fx)) / abs(Fraction(fx))
        worst = max(worst, float(r))
        if r > Fraction(eps):
            bad += 1
    return bad, worst
