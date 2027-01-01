"""Compression module.

Real, measured baselines live here (Gorilla XOR, block floating point, zlib). The author's own
codecs (`bzt-p`, `bzt-2l`) are still **declared unavailable**: they must first be compared
against ZFP, SZ3, SPERR and MGARD on the same data with the same error bound
(`docs/BENCHMARK_PROTOCOL.md`), which has not happened.

Nothing in this module claims a compression win for BZT. The measurements in
`results/compression.csv` compare the *combination* of a format and a generic codec.
"""
from core import declare_unavailable

from . import bfp, gorilla, loggrid

MODULE = "compression"

for _name, _reason in (
    ("bzt-p", "not ported: needs the error-bound and ratio audit against ZFP/SZ3 first"),
    ("bzt-2l", "not ported: no specification or test suite in the source repository"),
):
    declare_unavailable(_name, MODULE, _reason)

__all__ = ["MODULE", "bfp", "gorilla", "loggrid"]
