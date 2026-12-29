"""BZT-EC1 core: format contract, registry, metrics, CLI."""
from .errors import (BztError, EncodeError, InvalidCode, ModuleUnavailable, UnknownFormat,
                     UnsupportedValue)
from .format import Format, FormatInfo, to_fraction
from .metrics import error_metrics, summarize
from .registry import (all_formats, declare_unavailable, describe_all, get, names, register,
                       unavailable)

__all__ = [
    "BztError", "EncodeError", "InvalidCode", "ModuleUnavailable", "UnknownFormat",
    "UnsupportedValue", "Format", "FormatInfo", "to_fraction", "error_metrics", "summarize",
    "all_formats", "declare_unavailable", "describe_all", "get", "names", "register",
    "unavailable",
]
