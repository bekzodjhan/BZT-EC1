"""Format registry plus the catalogue of modules that are declared but unavailable."""
from __future__ import annotations

from .errors import ModuleUnavailable, UnknownFormat
from .format import Format

_formats: dict[str, Format] = {}
_unavailable: dict[str, dict] = {}


def register(fmt: Format, *, replace: bool = False) -> Format:
    if not isinstance(fmt, Format):
        raise TypeError(f"{fmt!r} is not a Format")
    if fmt.name in _formats and not replace:
        raise ValueError(f"format {fmt.name!r} is already registered")
    _formats[fmt.name] = fmt
    return fmt


def get(name: str) -> Format:
    try:
        return _formats[name]
    except KeyError:
        if name in _unavailable:
            entry = _unavailable[name]
            raise ModuleUnavailable(f"{name}: {entry['reason']}") from None
        raise UnknownFormat(f"unknown format {name!r}; known: {', '.join(sorted(_formats))}") from None


def names() -> list[str]:
    return sorted(_formats)


def all_formats() -> dict[str, Format]:
    return dict(_formats)


def declare_unavailable(name: str, module: str, reason: str) -> None:
    _unavailable[name] = {"name": name, "module": module, "reason": reason}


def unavailable() -> list[dict]:
    return [dict(v) for _, v in sorted(_unavailable.items())]


def describe_all() -> list[dict]:
    rows = []
    for name in names():
        d = _formats[name].describe()
        d["available"] = True
        rows.append(d)
    for entry in unavailable():
        rows.append({"name": entry["name"], "module": entry["module"],
                     "available": False, "reason": entry["reason"]})
    return rows
