"""Phase 0 of the execution roadmap: where does each layout constant actually live?

    python3 tools/layout_inventory.py            # check, exit 1 on a disagreement
    python3 tools/layout_inventory.py --write    # also refresh reports/audit/LAYOUT_INVENTORY.md

The same 32-bit layout is described in the Python engine, in the C sources and in
`docs/FORMAT_SPEC.md`. Three hand-maintained copies is how F-S8 and F-S9 happened, so this tool
extracts each copy, compares the fields that are genuinely comparable, and prints the difference.
It does not "fix" anything: an inventory that silently normalises is not an inventory.
"""

from __future__ import annotations

import argparse
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))          # a script run from tools/ must still see the package
CSRC = ROOT / "csrc"
REPORT = ROOT / "reports" / "audit" / "LAYOUT_INVENTORY.md"

C_DECL = re.compile(
    r"(?:static\s+)?const\s+afmt\s+(\w+)\s*=\s*\{\s*\"([^\"]*)\"\s*,"
    r"\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,"
    r"\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*,\s*(-?\d+)\s*\}")


def _geometry(fmt):
    """The object that owns E/M/N/F/grid/hull_s for this registered format, or None.

    A v1.4 hybrid delegates its geometry to `hull`; a plain adaptive format is the geometry; the
    v1.3 hybrids expose it through `hull` as well. Rather than guess, walk the attribute chain and
    take the first object that actually carries the layout.
    """
    for candidate in (getattr(fmt, "engine", None), getattr(getattr(fmt, "engine", None), "hull", None)):
        if candidate is not None and all(
                hasattr(candidate, f) for f in ("E", "M", "N", "F", "grid", "hull_s", "bias")):
            return candidate
    return None


def python_layouts() -> dict[str, dict]:
    import modules  # noqa: F401  (registers the formats)
    from core import names, get

    out = {}
    for name in sorted(names()):
        fmt = get(name)
        src = _geometry(fmt)
        if src is None:
            continue
        out[name] = {
            "source": "modules/numeric/engine",
            "E": src.E, "M": src.M, "N": src.N, "F": src.F,
            "grid": str(src.grid), "hull_s": src.hull_s,
            "bias": src.bias, "emax": (1 << src.E) - 1,
            "class_shift": src.F + src.N,
        }
    return out


def c_layouts() -> dict[str, dict]:
    out = {}
    for path in sorted(CSRC.glob("*.c")) + sorted(CSRC.glob("*.h")):
        text = path.read_text()
        for m in C_DECL.finditer(text):
            sym, name, E, M, N, F, grid, hull_s, bias, emax = m.groups()
            key = f"{path.name}:{sym}"          # keyed by file: a duplicated symbol must show up
            out[key] = {
                "source": f"{path.relative_to(ROOT)}",
                "symbol": sym,
                "name": name,
                "E": int(E), "M": int(M), "N": int(N), "F": int(F),
                "grid": int(grid), "hull_s": int(hull_s),
                "bias": int(bias), "emax": int(emax),
                "class_shift": int(F) + int(N),
            }
    return out


def doc_claims() -> list[tuple[str, str]]:
    """The literal numbers the specification text asserts, so a spec edit cannot drift silently."""
    text = (ROOT / "docs" / "FORMAT_SPEC.md").read_text()
    claims = []

    def slice_width(lo_label: str, hi_label: str, top_down: bool) -> str:
        """Width of a `| hi..lo |` table row, read from the bit numbers themselves."""
        m = re.search(r"\|\s*" + hi_label + r"\.\." + lo_label + r"\s*\|", text)
        if not m:
            return "NOT FOUND"
        hi, lo = int(hi_label), int(lo_label)
        return str(hi - lo + 1)

    # the class row is `30..29`, the exponent row `28..21`; the ring split is given in the prose
    claims.append(("class width (row 30..29)", slice_width("29", "30", True)))
    claims.append(("E width (row 28..21)", slice_width("21", "28", True)))
    claims.append(("F width (prose: r = bits 21..0)", slice_width("0", "21", True)))
    m = re.search(r"n` = bits 28\.\.22 \((\d+) bits", text)
    claims.append(("N width (prose: n = bits 28..22)", m.group(1) if m else "NOT FOUND"))
    m = re.search(r"u = r / 2\^(\d+)", text)
    claims.append(("uniform grid denominator is 2^F", m.group(1) if m else "NOT FOUND"))
    m = re.search(r"bias (\d+)", text)
    claims.append(("body bias", m.group(1) if m else "NOT FOUND"))
    return claims


# C symbol -> (python name, which fields to compare). `grid` is excluded where the symbol is a
# payload container rather than a grid: BZT_A21H names the split, not a grid (see report).
COMPARE = {
    "bzt.c:BZT_A21": ("a21", ("E", "M", "N", "F", "hull_s", "bias", "emax")),
    "bzt.c:BZT_A22": ("a22", ("E", "M", "N", "F", "hull_s", "bias", "emax")),
    "bzt.c:BZT_A23": ("a23", ("E", "M", "N", "F", "hull_s", "bias", "emax")),
    "bzt.c:BZT_A21_FIX": ("a21_fix", ("E", "M", "N", "F", "hull_s", "bias", "emax")),
    "bzt_fast.c:BZT_A21H": ("a21h14", ("E", "M", "N", "F", "hull_s", "bias", "emax")),
    "bench_v14.c:A21H_N9": ("a21h14_n9", ("E", "M", "N", "F", "hull_s", "bias", "emax")),
    "exhaustive.c:A21H_N9": ("a21h14_n9", ("E", "M", "N", "F", "hull_s", "bias", "emax")),
}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--write", action="store_true")
    args = ap.parse_args()

    py = python_layouts()
    cc = c_layouts()
    bad = 0
    rows = []
    for sym, (pyname, fields) in COMPARE.items():
        if sym not in cc:
            rows.append((sym, pyname, "MISSING IN C", "C"))
            bad += 1
            continue
        if pyname not in py:
            rows.append((sym, pyname, "MISSING IN PYTHON", "python"))
            bad += 1
            continue
        diffs = [f"{f}: C {cc[sym][f]} != py {py[pyname][f]}"
                 for f in fields if cc[sym][f] != py[pyname][f]]
        rows.append((sym, pyname, "; ".join(diffs) if diffs else "identical", cc[sym]["source"]))
        bad += bool(diffs)

    print(f"python layouts: {len(py)}, C layouts: {len(cc)}")
    for sym, pyname, verdict, src in rows:
        print(f"  {sym:14s} vs {pyname:12s} {verdict}   [{src}]")
    doc = dict(doc_claims())
    ref = py.get("a21h14", {})
    expected = {
        "class width (row 30..29)": 2,
        "E width (row 28..21)": ref.get("E"),
        "F width (prose: r = bits 21..0)": ref.get("F"),
        "N width (prose: n = bits 28..22)": ref.get("N"),
        "uniform grid denominator is 2^F": ref.get("F"),
        "body bias": ref.get("bias"),
    }
    print("\ndoc claims (docs/FORMAT_SPEC.md against the engine's layout):")
    for label, value in doc_claims():
        want = expected.get(label)
        ok = value != "NOT FOUND" and str(want) == value
        bad += not ok
        print(f"  {label}: found {value}, layout says {want} {'ok' if ok else 'MISMATCH'}")

    c_only = sorted(set(cc) - set(COMPARE))
    print("\nC layouts with no Python twin to compare:")
    for key in c_only:
        print(f"  {key:24s} {cc[key]}")
    by_symbol: dict[str, list[str]] = {}
    for key, row in cc.items():
        by_symbol.setdefault(row["symbol"], []).append(f"{row['source']} (name \"{row['name']}\")")
    dups = {s: where for s, where in by_symbol.items() if len(where) > 1}
    print("\nduplicated C symbols (one definition per symbol, or they will drift):")
    for sym, where in sorted(dups.items()):
        print(f"  {sym}: " + "; ".join(where))
    if not dups:
        print("  none")
    py_only = sorted(set(py) - {p for _s, p, _v, _src in rows})
    print("\npython layouts checked by no C symbol:")
    for name in py_only:
        print(f"  {name:14s} E={py[name]['E']} M={py[name]['M']} N={py[name]['N']} "
              f"F={py[name]['F']} grid={py[name]['grid']} hull_s={py[name]['hull_s']}")

    if args.write:
        lines = ["# Layout inventory (Phase 0)", "",
                 "Generated by `python3 tools/layout_inventory.py --write`. Do not edit by hand.", "",
                 "## Python engine", "",
                 "| format | E | M | N | F | grid | hull_s | bias | emax | class_shift |",
                 "|---|---|---|---|---|---|---|---|---|---|"]
        for name, row in sorted(py.items()):
            lines.append(f"| `{name}` | {row['E']} | {row['M']} | {row['N']} | {row['F']} | "
                         f"{row['grid']} | {row['hull_s']} | {row['bias']} | {row['emax']} | "
                         f"{row['class_shift']} |")
        lines += ["", "## C sources", "",
                  "| symbol | file | name | E | M | N | F | grid | hull_s | bias | emax |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for sym, row in sorted(cc.items()):
            lines.append(f"| `{sym}` | `{row['source']}` | `{row['name']}` | {row['E']} | {row['M']} "
                         f"| {row['N']} | {row['F']} | {row['grid']} | {row['hull_s']} | "
                         f"{row['bias']} | {row['emax']} |")
        lines += ["", "## Cross-check", "", "| C declaration | Python format | verdict |", "|---|---|---|"]
        for sym, pyname, verdict, _src in rows:
            lines.append(f"| `{sym}` | `{pyname}` | {verdict} |")
        lines += ["", "## Duplicated C symbols", ""]
        if dups:
            for sym, where in sorted(dups.items()):
                lines.append(f"- `{sym}`: " + "; ".join(where))
        else:
            lines.append("- none")
        lines += ["", "## `docs/FORMAT_SPEC.md` claims vs the engine", "",
                  "| claim | value in the doc | layout says |", "|---|---|---|"]
        for label, value in doc_claims():
            lines.append(f"| {label} | {value} | {expected.get(label)} |")
        REPORT.parent.mkdir(parents=True, exist_ok=True)
        REPORT.write_text("\n".join(lines) + "\n")
        print(f"\nwrote {REPORT.relative_to(ROOT)}")

    print(f"\n{'OK' if not bad else f'{bad} disagreement(s)'}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
