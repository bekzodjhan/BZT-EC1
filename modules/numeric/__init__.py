"""Numeric formats: the adaptive family plus three baselines.

Importing this module registers every format in the core registry, so `get("a21h14")` works
from anywhere after `import modules.numeric`.
"""
from core import register

from .a21h import A21H, A21H_N9, ZONE_VARIANTS, A21H14, A21H14N9
from .a21h1 import A21H1_HULL, A21H1_UNIFORM
from .legacy import LEGACY
from .p24 import P24_FORMAT
from .posit32 import POSIT32
from .q1616 import Q1616_FORMAT
from .zfamily import MEMBERS as Z_MEMBERS

for _fmt in (A21H, A21H_N9, P24_FORMAT, Q1616_FORMAT, POSIT32):
    register(_fmt)
for _fmt in Z_MEMBERS:
    register(_fmt)
for _fmt in ZONE_VARIANTS.values():
    register(_fmt)
for _fmt in (A21H1_HULL, A21H1_UNIFORM):
    register(_fmt)
for _fmt in LEGACY:
    register(_fmt)

ACCEPTED = ("a21h14",)
BASELINES = ("p24", "q1616", "posit32")
EXPERIMENTAL = (tuple(f.name for f in Z_MEMBERS)
                + ("a21h14_n9", "a21h1h", "a21h1u")
                + tuple(f"a21h_n{n}" for n in ZONE_VARIANTS))
LEGACY_NAMES = tuple(fmt.name for fmt in LEGACY)

__all__ = ["A21H", "A21H_N9", "A21H14", "A21H14N9", "P24_FORMAT", "Q1616_FORMAT", "POSIT32", "Z_MEMBERS",
           "ACCEPTED", "BASELINES", "EXPERIMENTAL", "LEGACY", "LEGACY_NAMES", "ZONE_VARIANTS"]
