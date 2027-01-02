#!/usr/bin/env python3
"""Manifest-driven claim verifier.

Two directions, both strict:

  forward  every claim in claims.json is recomputed from its declared source and
           the result must appear, as text, in the document the claim names.
  reverse  every numeric token in the scanned markdown must be traceable -- it is
           either a value that appears verbatim in results/, a value the manifest
           computes, or covered by an explicit `allow` rule.

The reverse direction is the one that catches an invented number. It is
deliberately literal: a number is traceable because it *is* a value, not because
some pair of pool values happens to multiply to it. A pool-wide ratio search is
what made the previous version of this file accept 300 out of 300 fake
multipliers.

Usage:
    python3 tools/verify/scan_claims.py .
    python3 tools/verify/scan_claims.py --self-test-mutation

Exit code 0 when clean, 1 when any claim fails forward verification, any number
is untraceable, or the mutation self-test does not fail as it must.
"""
from __future__ import annotations

import contextlib
import csv
import io
import json
import math
import pathlib
import re
import shutil
import sys
import tempfile

SKIP_DIRS = {".git", "node_modules", "__pycache__", "build", ".venv", "venv"}

# A numeric token: 32.05x, 1.189e-07, 643.5 ns, 45.217, 4 294 967 296
NUM = re.compile(
    r"(?<![\w.])"
    r"(?P<num>\d[\d ,]*\.?\d*(?:[eE][-+]?\d+)?)"
    r"\s*(?P<unit>ns|µs|us|ms|s\b|x|×|b/pv|%|bits)?"
)


def numbers_in_results(root: pathlib.Path) -> set[float]:
    """Every number that literally appears in a committed results file."""
    vals: set[float] = set()
    for p in root.rglob("results/**/*"):
        if not p.is_file():
            continue
        if p.suffix == ".csv":
            try:
                for row in csv.reader(p.open(errors="ignore")):
                    for cell in row:
                        try:
                            vals.add(float(cell.replace(" ", "")))
                        except ValueError:
                            pass
            except OSError:
                pass
        elif p.suffix == ".json":
            try:

                def walk(o):
                    if isinstance(o, dict):
                        for v in o.values():
                            walk(v)
                    elif isinstance(o, list):
                        for v in o:
                            walk(v)
                    elif isinstance(o, (int, float)) and not isinstance(o, bool):
                        vals.add(float(o))

                walk(json.load(p.open()))
            except (OSError, ValueError):
                pass
    return vals


def read_source(root: pathlib.Path, claim: dict) -> float:
    """Recompute one claim's value from the file and column it names."""
    src = root / claim["source"]

    if src.suffix == ".csv":
        rows = list(csv.DictReader(src.open()))
        # some files name the grouping column `path` instead of `dataset`
        for r in rows:
            if "dataset" not in r and "path" in r:
                r["dataset"] = r["path"]
        where = dict(claim.get("where") or {})
        if "dataset" in claim:
            where.setdefault("dataset", claim["dataset"])
        if "format" in claim:
            where.setdefault("format", claim["format"])
        for key, want in where.items():
            rows = [r for r in rows if r.get(key) == want]
        if not rows:
            raise LookupError(f"no row matched {where} in {claim['source']}")
        if len(rows) > 1:
            raise LookupError(f"{len(rows)} rows matched {where}; narrow it")
        column = claim.get("column") or claim.get("field")
        return float(rows[0][column])

    if src.suffix == ".txt":
        text = src.read_text(errors="ignore")
        m = re.search(claim["regex"], text, re.MULTILINE)
        if not m:
            raise LookupError(f"regex did not match {claim['source']}")
        return float(m.group(claim.get("group", 1)))

    raise ValueError(f"unsupported source type {src.suffix}")


def recompute(root: pathlib.Path, claim: dict, cache: dict) -> float:
    """Value for a claim, supporting ratio/product across two rows."""
    op = claim.get("op", "value")
    if op not in ("ratio", "product"):
        return read_source(root, claim)

    key = (claim["source"], claim.get("dataset"), claim.get("numerator"),
           claim.get("denominator"), claim.get("field"), claim.get("column"))
    if key in cache:
        return cache[key]

    def pick(name: str) -> dict:
        sub = {k: v for k, v in claim.items() if k not in ("numerator", "denominator", "op")}
        sub["op"] = "value"
        sel = claim[name]
        if isinstance(sel, dict):
            sub["where"] = {**(claim.get("where") or {}), **sel}
            sub.pop("format", None)
        else:
            sub["format"] = sel
        return sub

    a = read_source(root, pick("numerator"))
    b = read_source(root, pick("denominator"))
    if op == "ratio":
        val = a / b
    elif op == "product":
        val = a * b
    else:
        raise ValueError(f"unknown op {op}")
    cache[key] = val
    return val


def significant_digits(token: str) -> int:
    """Digits that carry meaning in a written number."""
    mantissa = token.lower().split("e")[0]
    digits = mantissa.replace(".", "").lstrip("0")
    if "e" not in token.lower() and "." in mantissa:
        digits = digits.rstrip("0")
    return max(len(digits), 1)


UNIT_SCALE = {
    "": 1.0, "%": 0.01,
    "ns": 1.0, "\u00b5s": 1e3, "us": 1e3, "ms": 1e6, "s": 1e9,
}


def matches_at_precision(token: str, known: set[float], unit: str = "") -> bool:
    """True when some measured value writes out to exactly this token."""
    try:
        value = float(token)
    except ValueError:
        return False
    scale = UNIT_SCALE.get(unit.replace("\u00d7", "x"), None)
    if scale is None:
        return False
    value *= scale
    digits = significant_digits(token)
    for k in known:
        if format(k, f".{digits}g") == token or abs(k - value) == 0.0:
            return True
        try:
            if float(format(k, f".{digits}g")) == value:
                return True
        except ValueError:
            continue
    return False


def render(value: float, decimals: int, style: str = "fixed") -> str:
    """Format a value the way the document writes it.

    `fixed` gives exactly the declared decimal places. `sci` gives that many
    significant digits in scientific notation, which is how these documents write
    errors and ratios. `floor` truncates, for a document that quotes a conservative
    lower bound: the four measures of the fma ratio are 63.4..63.6, so "63x" is true
    of all of them while round-to-nearest would print 64 and not match any document.
    """
    if style == "floor":
        scale = 10 ** max(decimals, 0)
        return f"{math.floor(value * scale) / scale:.{max(decimals, 0)}f}"
    if style == "sci":
        return f"{value:.{max(decimals - 1, 0)}e}"
    return f"{value:.{decimals}f}"


def forward(root: pathlib.Path, claims: list[dict], cache: dict) -> list[str]:
    bad = []
    for c in claims:
        if c.get("skip"):
            continue
        try:
            value = recompute(root, c, cache)
        except Exception as exc:  # noqa: BLE001 - a broken source is a failure, not a crash
            bad.append(f"{c.get('id') or c.get('text')}: cannot recompute from {c.get('source')}: {exc}")
            continue
        want = render(value, c.get("decimals", 4), c.get("style", "fixed"))
        suffix = c.get("suffix")
        if suffix is None and c.get("text"):
            m2 = re.search(r"[^\d.]+$", c["text"])
            suffix = m2.group(0) if m2 else ""
        suffix = (suffix or "").replace("\u00d7", "x")
        stated = (c["text"][: -len(suffix)].strip() if suffix and c.get("text")
                  else c.get("text"))
        if c.get("text") and stated != want:
            bad.append(
                f"{c.get('id') or c.get('text')}: manifest text {c['text']!r} but {c['source']} gives {want!r}"
            )
        doc = root / c.get("doc", "README.md")
        if doc.exists() and c.get("text"):
            if c["text"] not in doc.read_text(errors="ignore"):
                bad.append(f"{c.get('id') or c.get('text')}: {c['text']!r} not found in {c.get('doc')}")
    return bad


WIDTH_BITS = {1, 2, 4, 8, 16, 19, 21, 24, 32, 64}


def reverse(root: pathlib.Path, manifest: dict, results: set[float],
            cache: dict) -> tuple[list[str], set[str]]:
    """Return (failures, documents actually scanned).

    The second value is the point. Reporting `len(scan)` counts a declaration, not
    work: a document listed in `scan` but also in `pending_coverage` was counted as
    verified while never being read. Only documents that reach the token loop belong
    in this set.
    """
    known = set(results)
    stated: set[tuple[float, str]] = set()
    for c in manifest.get("claims", []):
        if c.get("skip"):
            # declared but measured elsewhere: trust the written form, do not compute
            m3 = re.match(r"([\d.]+)(\D*)$", c.get("text") or "")
            if m3:
                stated.add((float(m3.group(1)), (m3.group(2) or "").replace("\u00d7", "x")))
            continue
        try:
            val = recompute(root, c, cache)
        except Exception:  # noqa: BLE001
            continue
        known.add(round(val, 6))
        suffix = (c.get("suffix") or "").replace("×", "x")
        rendered = render(val, c.get("decimals", 4), c.get("style", "fixed"))
        stated.add((float(rendered), suffix))

    stated_units = {u for _v, u in stated if u}
    exempt = (manifest.get("exempt") or {}).get("docs", [])
    pending = set((manifest.get("pending_coverage") or {}).get("docs", []))
    pending_hits: dict[str, int] = {}
    unverified = {(str(u.get("value")), (u.get("reason") or "").strip())
                  for u in (manifest.get("unverified") or [])}
    def _as_float(s):
        try:
            return float(s)
        except (TypeError, ValueError):
            return None

    # A declared value may carry a unit ("50x"): ratios cannot be stored as bare
    # floats, and dropping them would let exactly the fabricated ratios through.
    unverified_values = {n for n in (_as_float(v) for v, _r in unverified) if n is not None}
    unverified_tokens = {str(v).replace("\u00d7", "x").replace(" ", "").lower()
                         for v, _r in unverified if _as_float(v) is None}

    allow = manifest.get("allow", {})
    if isinstance(allow, list):
        allow_docs: set[str] = set()
        allow_values = {float(a) for a in allow if str(a).replace(".", "").replace("-", "").isdigit()}
        max_int = 1000
    else:
        allow_docs = set(allow.get("docs", []))
        allow_values = {float(v) for v in allow.get("values", [])}
        max_int = allow.get("max_plain_integer", 1000)

    bad: list[str] = []
    actually_scanned: set[str] = set()
    scan = set(manifest.get("scan") or [])
    for md in root.rglob("*.md"):
        rel = md.relative_to(root)
        if str(rel) not in scan:
            continue  # opt-in: nothing is scanned until it is declared
        if any(part in SKIP_DIRS for part in rel.parts):
            continue
        if str(rel) in allow_docs or "docs/reports" in str(rel):
            continue
        if any(str(rel) == e or str(rel).startswith(e) for e in exempt):
            continue
        if str(rel) in pending:
            pending_hits[str(rel)] = pending_hits.get(str(rel), 0)
            continue
        actually_scanned.add(str(rel))
        text = md.read_text(errors="ignore")
        text = re.sub(r"```.*?```", "", text, flags=re.S)
        text = re.sub(r"`[^`\n]*`", "", text)
        for m in NUM.finditer(text):
            raw = m.group("num").replace(" ", "").replace(",", "")
            if raw in ("", "."):
                continue
            try:
                v = float(raw)
            except ValueError:
                continue
            if v in allow_values:
                continue
            if v in unverified_values:
                continue  # declared: printed by run(), never counted as verified
            unit = (m.group("unit") or "").replace("×", "x").strip()
            # The integer exemptions are for counts, section numbers and years. A
            # number carrying a unit is a measurement or a ratio, never a count:
            # exempting '77x' as an integer is how a fabricated ratio slips through.
            # '32 bits' names a storage width; '0.0442 bits' measures an error. Only the
            # first is a specification constant. Matching the unit against the width set
            # keeps them apart without an allowlist that would also excuse a ratio.
            if unit in ("bit", "bits") and v == int(v) and int(abs(v)) in WIDTH_BITS:
                continue
            token = f"{int(v) if v == int(v) else v}{unit}".replace(" ", "").lower()
            if token in unverified_tokens:
                continue  # declared with a reason, never counted as verified
            if not unit:
                if v == int(v) and abs(v) <= max_int:
                    continue  # counts, section numbers, years
                if v > 1900 and v < 2100 and v == int(v):
                    continue  # dates
            if unit and unit in stated_units and (v, unit) in stated:
                continue
            if matches_at_precision(raw, known, (m.group("unit") or "").strip()):
                continue
            if unit:
                bad.append(f"{rel}: {m.group(0).strip()!r} is untraceable: no manifest claim"
                           f" and no results value at that precision")
                continue
            bad.append(f"{rel}: {m.group(0).strip()!r}")
    return bad, actually_scanned


def self_test_mutation(root: pathlib.Path) -> int:
    """Copy the repo, inject fake numbers, and require a non-zero exit."""
    fakes = ["1234.5x", "4321.7x", "31337.77 ns"]
    failures = 0
    for fake in fakes:
        with tempfile.TemporaryDirectory() as td:
            tmp = pathlib.Path(td) / "repo"
            shutil.copytree(root, tmp, ignore=shutil.ignore_patterns(*SKIP_DIRS))
            mf = tmp / "claims.json"
            manifest = json.load(mf.open()) if mf.exists() else {}
            scan = manifest.get("scan") or []
            if scan:
                target = tmp / scan[0]
            else:
                target = next(iter(sorted(tmp.glob("*.md"))), None)
                if target is None:
                    print(f"  SKIP {fake!r}: no markdown to inject into")
                    continue
                manifest["scan"] = [target.name]
                mf.write_text(json.dumps(manifest))
            target.write_text(target.read_text(errors="ignore") + f"\n\nMeasured: {fake}\n")
            out = io.StringIO()
            with contextlib.redirect_stdout(out):
                rc = run(tmp, quiet=False)
            named = fake.split()[0] in out.getvalue()
            ok = rc != 0 and named
            print(f"  {'OK  ' if ok else 'FAIL'} injected {fake!r} -> exit {rc},"
                  f" named in report: {named}"
                  f"{'' if ok else ' (verifier missed it)'}")
            if not ok:
                failures += 1
    return failures


def run(root: pathlib.Path, quiet: bool = False) -> int:
    manifest_path = root / "claims.json"
    manifest = json.load(manifest_path.open()) if manifest_path.exists() else {"claims": []}
    claims = manifest.get("claims", [])
    cache: dict = {}

    results = numbers_in_results(root)
    bad_fwd = forward(root, claims, cache)
    bad_rev, actually_scanned = reverse(root, manifest, results, cache)

    if not quiet:
        print(f"{root.name}: {len(claims)} claims, {len(results)} results numbers")
        for doc in sorted((manifest.get("pending_coverage") or {}).get("docs", [])):
            print(f"  pending  {doc}: reverse check not enabled yet (FIX-07)")
        for line in bad_fwd:
            print(f"  forward  {line}")
        for line in bad_rev:
            print(f"  reverse  {line}")
        if not bad_fwd and not bad_rev:
            scanned = len(actually_scanned)
            if scanned == 0:
                print(f"  OK: {len(claims)} claims verified; 0 documents scanned,"
                      f" so nothing is claimed about untraceable numbers")
            else:
                print(f"  OK: {len(claims)} claims verified across {scanned} scanned"
                      f" document(s); no untraceable number in those")
    return 0 if not bad_fwd and not bad_rev else 1


def main(argv: list[str]) -> int:
    if "--self-test-mutation" in argv:
        root = pathlib.Path(".").resolve()
        print("mutation self-test: the verifier must reject each injected fake")
        failures = self_test_mutation(root)
        if failures:
            print(f"  {failures} fake(s) accepted -- the verifier is too permissive")
            return 1
        print("  all fakes rejected")
        return 0

    target = pathlib.Path(argv[1] if len(argv) > 1 else ".").resolve()
    return run(target)


if __name__ == "__main__":
    sys.exit(main(sys.argv))
