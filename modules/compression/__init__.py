"""Compression module — declared, not implemented.

BZT-EC1 does not ship a compressor yet. The catalogue entry exists so `list-modules` shows
the gap instead of hiding it: a caller gets `ModuleUnavailable` with a reason, never a silent
fallback.

Candidates to audit before anything lands here (P0 of the roadmap): BZT-P and BZT-2L from
`bekzodjhan/Bekzodjon-Teoriyasi`, compared against ZFP / SZ3 / SPERR / MGARD on the same data
with the same error bound. Nothing is accepted without that comparison.
"""
from core import declare_unavailable

MODULE = "compression"

for _name, _reason in (
    ("bzt-p", "not ported: needs the error-bound and ratio audit against ZFP/SZ3 first"),
    ("bzt-2l", "not ported: no specification or test suite in the source repository"),
):
    declare_unavailable(_name, MODULE, _reason)

__all__ = ["MODULE"]
