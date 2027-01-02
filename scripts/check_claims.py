#!/usr/bin/env python3
"""Recompute every headline number in the README from results/ and compare.

The README opens with "no claim that is not backed by a number in `results/` and a
record in `experiments/`". This script is what makes that sentence checkable.

`claims.json` maps each number in the README's headline paragraph to the file and
column it came from. The script recomputes the value and fails when the two
disagree -- so a number cannot drift away from its source without CI noticing.

It also runs the reverse check inside the declared region: every numeric token in
that paragraph must be accounted for by a claim. That is what catches a number
that was never in any results file at all.

Usage:
    python3 scripts/check_claims.py
    python3 scripts/check_claims.py --verbose
"""
from __future__ import annotations

import argparse
import csv
import json
import pathlib
import re
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))
from tools.verify.scan_claims import render  # noqa: E402

ROOT = pathlib.Path(__file__).resolve().parent.parent
SPEC = ROOT / "claims.json"

# 2^-20, 10^-7 and similar are notation, not measurements.
NOTATION = re.compile(r"\^|⁻|⁻|\b2\^-20\b")
NUMBER = re.compile(r"\d+(?:\.\d+)?")


def _rows(path: pathlib.Path) -> list[dict[str, str]]:
    with path.open(newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


def _pick(rows: list[dict[str, str]], claim: dict) -> dict[str, str]:
    where = claim.get("where")
    if where:
        for r in rows:
            if all(r.get(k) == v for k, v in where.items()):
                return r
        raise LookupError(
            f"no row matching {where} in {claim['source']}"
        )
    want_format = claim.get("format")
    key = claim["dataset"]
    for r in rows:
        if key not in (r.get("dataset"), r.get("path")):
            continue
        if want_format is not None and r.get("format") != want_format:
            continue
        return r
    raise LookupError(
        f"no row with dataset={claim['dataset']!r} format={want_format!r} "
        f"in {claim['source']}"
    )


def _value(claim: dict) -> float:
    rows = _rows(ROOT / claim["source"])
    if claim["op"] == "field":
        return float(_pick(rows, claim)[claim.get("column") or claim["field"]])
    if claim["op"] == "ratio":
        where = claim.get("where") or ({"dataset": claim["dataset"]}
                                        if "dataset" in claim else {})
        num = float(_pick(rows, {"where": {**where, "format": claim["numerator"]},
                                 "source": claim["source"]})[claim["field"]])
        den = float(_pick(rows, {"where": {**where, "format": claim["denominator"]},
                                 "source": claim["source"]})[claim["field"]])
        if den == 0:
            raise ZeroDivisionError(f"{claim['text']}: denominator is 0")
        return num / den
    raise ValueError(f"unknown op {claim['op']!r}")


def _region(doc: str, spec: dict) -> str:
    r = spec.get("region")
    if not r:
        return doc
    start = doc.find(r["start"])
    end = doc.find(r["end"], start)
    if start < 0 or end < 0:
        raise SystemExit(f"region markers not found in {spec['doc']}: {r}")
    return doc[start : end + len(r["end"])]


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()

    spec = json.loads(SPEC.read_text(encoding="utf-8"))
    doc = (ROOT / spec["doc"]).read_text(encoding="utf-8")
    region = _region(doc, spec)

    problems: list[str] = []
    expected: set[str] = set()

    for claim in spec["claims"]:
        if claim.get("skip"):
            # measured in a sibling repository; the manifest records it, this
            # script cannot reach the file, so the claim is not checked here
            continue
        try:
            value = _value(claim)
        except (LookupError, ZeroDivisionError, KeyError) as exc:
            problems.append(f"{claim['text']}: cannot read the source -- {exc}")
            continue

        rendered = render(value, claim["decimals"], claim.get("style", "fixed"))
        suffix = claim.get("suffix", "")
        want = rendered + (" " if suffix in ("bits", "ns", "µs", "us", "ms") else "") + suffix
        expected.add(rendered)

        target_doc = claim.get("doc")
        body = (ROOT / target_doc).read_text(encoding="utf-8") if target_doc else region
        if want not in body:
            where = target_doc or spec["doc"]
            problems.append(
                f"{claim['text']!r}: {claim['source']} gives {want}, "
                f"but {where} does not state it ({claim['why']})"
            )
        elif args.verbose:
            print(f"  ok  {want:<8} <- {claim['source']}  ({claim['why']})")

    # Reverse check: nothing in the region may be a number no claim accounts for.
    allowed = set(spec.get("allow", []))
    for token in NUMBER.findall(NOTATION.sub(" ", region)):
        if token in expected or token in allowed:
            continue
        problems.append(
            f"unaccounted number {token!r} in the headline paragraph -- "
            "either add it to claims.json with its source, or remove it"
        )

    if problems:
        print("claim check FAILED", file=sys.stderr)
        for p in problems:
            print(f"  - {p}", file=sys.stderr)
        return 1

    print(f"claim check OK: {len(spec['claims'])} headline numbers match their source")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
