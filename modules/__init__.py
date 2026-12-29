"""BZT-EC1 modules. Importing this package registers every format and catalogue entry."""
from . import ai  # noqa: F401  (declares the unavailable AI modules)
from . import compression  # noqa: F401  (declares the unavailable compressors)
from . import compute  # noqa: F401
from . import numeric  # noqa: F401  (registers the formats)

__all__ = ["ai", "compression", "compute", "numeric"]
