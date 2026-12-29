"""Exception types shared by every module.

A module never raises a bare `Exception`: callers switch on these types.
"""
from __future__ import annotations


class BztError(Exception):
    """Base class for every error raised by the ecosystem."""


class UnknownFormat(BztError):
    """The requested format name is not registered."""


class InvalidCode(BztError):
    """A code outside the format's code space, or a malformed one."""


class EncodeError(BztError):
    """A value that cannot be represented (e.g. out of the fixed-point domain)."""


class UnsupportedValue(BztError):
    """The input type is not accepted (e.g. a non-finite float)."""


class ModuleUnavailable(BztError):
    """The module exists in the catalogue but its dependency or code is absent."""
