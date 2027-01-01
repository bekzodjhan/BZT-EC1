#!/usr/bin/env python3
"""Fail when the version declared in pyproject.toml disagrees with the docs.

The three places that must agree:

  pyproject.toml                    version = "X.Y.Z"
  README.md                         **Research preview (vX.Y.Z).**
  README_UZ.md                      **Tadqiqot ko'rinishi (vX.Y.Z).**
  CHANGELOG.md                      the first ``## X.Y.Z`` heading

Historical annotations such as ``## Bitta manba (v0.10.0)`` are deliberately not
matched: they record when a feature landed, not what version this is.

Usage:
    python3 scripts/check_version_sync.py          # exit 1 on drift
    python3 scripts/check_version_sync.py --fix    # rewrite the docs
"""
from __future__ import annotations

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent

PYPROJECT = re.compile(r'^version\s*=\s*"([^"]+)"', re.MULTILINE)
README_EN = re.compile(r"\*\*Research preview \(v([0-9][^)]*)\)\.\*\*")
README_UZ = re.compile(r"\*\*Tadqiqot ko[‘']rinishi \(v([0-9][^)]*)\)\.\*\*")
CHANGELOG = re.compile(r"^## ([0-9]+\.[0-9]+\.[0-9]+)", re.MULTILINE)


def _find(path: pathlib.Path, pattern: re.Pattern[str], label: str) -> str:
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise SystemExit(f"{label}: {path.name} not found in {ROOT}")
    m = pattern.search(text)
    if not m:
        raise SystemExit(f"{label}: no version pattern matched in {path.name}")
    return m.group(1)


def _rewrite(path: pathlib.Path, pattern: re.Pattern[str], version: str) -> None:
    text = path.read_text(encoding="utf-8")
    new, n = pattern.subn(
        lambda m: m.group(0).replace(f"v{m.group(1)}", f"v{version}"), text, count=1
    )
    if n:
        path.write_text(new, encoding="utf-8")


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--fix", action="store_true", help="rewrite READMEs and CHANGELOG to match pyproject")
    args = ap.parse_args()

    declared = _find(ROOT / "pyproject.toml", PYPROJECT, "pyproject.toml")
    sources = {
        "README.md": (ROOT / "README.md", README_EN),
        "README_UZ.md": (ROOT / "README_UZ.md", README_UZ),
        "CHANGELOG.md": (ROOT / "CHANGELOG.md", CHANGELOG),
    }

    drift = []
    for name, (path, pattern) in sources.items():
        found = _find(path, pattern, name)
        if found != declared:
            drift.append((name, found))

    if not drift:
        print(f"version sync OK: all sources report {declared}")
        return 0

    if args.fix:
        for name, _ in drift:
            path, pattern = sources[name]
            _rewrite(path, pattern, declared)
        print(f"rewrote {len(drift)} file(s) to {declared}")
        return 0

    print(f"version drift: pyproject.toml declares {declared}", file=sys.stderr)
    for name, found in drift:
        print(f"  {name}: {found}", file=sys.stderr)
    print("run `python3 scripts/check_version_sync.py --fix` to sync", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
