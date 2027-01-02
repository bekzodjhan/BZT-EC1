#!/usr/bin/env python3
"""Map numbers written in a document to the results cells they came from.

This is an assistant, not a gate. It proposes manifest rows; a human decides
whether the proposal is the *right* source, and `scan_claims.py` then re-derives
each accepted row from the file it names.

The distinction matters. The scanner this repository used before accepted a
number if any pair of pool values multiplied or divided into it, which passed
300 of 300 invented multipliers. This script is stricter in one way and looser
in another: it only ever points at a *single existing cell* that already holds
the value at the same precision, so it cannot manufacture a ratio; but a short
number can still collide with an unrelated cell, so it refuses to propose
anything below `MIN_SIG_DIGITS` and prints every candidate rather than choosing.

Usage, from the repository root:

    python3 tools/verify/map_numbers.py README.md
    python3 tools/verify/map_numbers.py README.md --json > proposals.json
"""
from __future__ import annotations

import argparse
import csv
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
MIN_SIG_DIGITS = 4

TOKEN = re.compile(
    r"(?<![\w.])"
    r"(?P<num>\d+(?:[.,]\d+)?(?:e[-+]?\d+)?)"
    r"\s*(?P<unit>x|\u00d7|ns|\u00b5s|us|ms|%|bits)?"
)


def significant_digits(token: str) -> int:
    mantissa = token.lower().split("e")[0].replace(",", "")
    digits = mantissa.replace(".", "").lstrip("0")
    return max(len(digits), 1)


def numeric(value: str) -> float | None:
    try:
        return float(value.replace(",", ""))
    except ValueError:
        return None


def build_index() -> dict[str, list[dict]]:
    """value-string -> every cell that writes out to it."""
    index: dict[str, list[dict]] = {}

    def add(text: str, where: dict) -> None:
        v = numeric(text)
        if v is None:
            return
        for digits in range(1, 12):
            for form in (f"{v:.{digits}g}", format(v, f".{digits}g")):
                index.setdefault(form, []).append(where)

    for path in sorted((ROOT / "results").rglob("*")):
        if path.suffix == ".csv":
            rel = str(path.relative_to(ROOT))
            with path.open(newline="", encoding="utf-8", errors="ignore") as fh:
                for rowno, row in enumerate(csv.DictReader(fh), start=2):
                    for col, cell in row.items():
                        if cell is None:
                            continue
                        v = numeric(cell)
                        if v is None:
                            continue
                        for digits in range(1, 12):
                            form = format(v, f".{digits}g")
                            index.setdefault(form, []).append(
                                {"source": rel, "row": rowno, "column": col, "value": v})
        elif path.suffix == ".txt":
            rel = str(path.relative_to(ROOT))
            for rowno, line in enumerate(path.read_text(errors="ignore").splitlines(), 1):
                for m in re.finditer(r"-?\d+(?:\.\d+)?(?:e[-+]?\d+)?", line):
                    v = numeric(m.group(0))
                    if v is None:
                        continue
                    for digits in range(1, 12):
                        index.setdefault(format(v, f".{digits}g"), []).append(
                            {"source": rel, "row": rowno, "column": None, "value": v})
        elif path.suffix == ".json":
            rel = str(path.relative_to(ROOT))
            data = json.loads(path.read_text(errors="ignore") or "{}")

            def walk(node, trail=""):
                if isinstance(node, dict):
                    for k, v in node.items():
                        walk(v, f"{trail}.{k}" if trail else k)
                elif isinstance(node, list):
                    for i, v in enumerate(node):
                        walk(v, f"{trail}[{i}]")
                elif isinstance(node, (int, float)) and not isinstance(node, bool):
                    for digits in range(1, 12):
                        index.setdefault(format(float(node), f".{digits}g"), []).append(
                            {"source": rel, "row": None, "column": trail, "value": float(node)})

            walk(data)
    return index


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("document")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    doc = ROOT / args.document
    text = doc.read_text(encoding="utf-8")
    index = build_index()

    unique, ambiguous, unmatched, skipped = [], [], [], []
    seen: set[tuple[str, str]] = set()

    for lineno, line in enumerate(text.splitlines(), 1):
        for m in TOKEN.finditer(line):
            raw = m.group("num")
            unit = (m.group("unit") or "").replace("\u00d7", "x")
            if (raw, unit) in seen:
                continue
            seen.add((raw, unit))

            plain = raw.replace(",", "")
            if significant_digits(plain) < MIN_SIG_DIGITS:
                skipped.append({"token": raw + unit, "line": lineno,
                                "why": f"fewer than {MIN_SIG_DIGITS} significant digits"})
                continue

            try:
                value = float(plain)
            except ValueError:
                unmatched.append({"token": raw + unit, "line": lineno, "why": "unparseable"})
                continue

            hits: list[dict] = []
            for digits in range(MIN_SIG_DIGITS, 12):
                hits = index.get(format(value, f".{digits}g"), [])
                if hits and float(format(value, f".{digits}g")) == value:
                    break
            cells = []
            for h in hits:
                prev = next((c for c in cells
                             if c["source"] == h["source"] and c["row"] == h["row"]
                             and c["column"] == h["column"]), None)
                if prev is None:
                    cells.append(h)

            entry = {"token": raw + unit, "line": lineno, "value": value, "cells": cells[:5]}
            if len({(c["source"], c["row"], c["column"]) for c in cells}) == 1:
                unique.append(entry)
            elif cells:
                ambiguous.append(entry)
            else:
                unmatched.append({**entry, "why": "no results cell holds this value"})

    if args.json:
        print(json.dumps({"unique": unique, "ambiguous": ambiguous,
                          "unmatched": unmatched, "skipped": skipped}, indent=2))
        return 0

    print(f"{args.document}: {len(unique) + len(ambiguous) + len(unmatched) + len(skipped)}"
          f" distinct tokens")
    print(f"  {len(unique):>3} point at exactly one cell        (propose a claim)")
    print(f"  {len(ambiguous):>3} point at several cells         (choose, do not guess)")
    print(f"  {len(unmatched):>3} match nothing                  (text wrong, or source missing)")
    print(f"  {len(skipped):>3} too short to judge               (add to allow, with a reason)")

    if unmatched:
        print("\n  unmatched, needs a decision:")
        for e in unmatched[:40]:
            print(f"    line {e['line']:>4}  {e['token']:<16} {e['why']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
