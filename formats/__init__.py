"""Public format package.

`formats` is the public name for the numeric formats; the implementation lives in
`modules/numeric/` (see `docs/MASTER_ARCHITECTURE.md` for the mapping and the migration plan).
Importing this package is enough to register every format.
"""
import modules.numeric  # noqa: F401  (registers a21h14, a21h14_n9, p24, q1616, posit32)
from core import get
from formats import _native

__all__ = ["get", "_native"]
