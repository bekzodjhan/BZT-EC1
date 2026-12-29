"""`bzt-ec1` command line: one entry point for every module.

    bzt-ec1 list-modules
    bzt-ec1 inspect-format a21h14
    bzt-ec1 encode a21h14 1.0000001
    bzt-ec1 decode a21h14 0x49ad7f
    bzt-ec1 self-test
    bzt-ec1 test --all
    bzt-ec1 benchmark --suite all
    bzt-ec1 reproduce-report
"""
from __future__ import annotations

import argparse
import json
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import modules  # noqa: E402,F401  (registers every format and catalogue entry)
from core import BztError, ModuleUnavailable, describe_all, get, names  # noqa: E402
from core.format import to_fraction  # noqa: E402


def _fmt_value(v) -> str:
    if isinstance(v, Fraction):
        return f"{float(v):.17g}  ({v})"
    return str(v)


def cmd_list_modules(args) -> int:
    rows = describe_all()
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    print(f"{'name':<14}{'status':<14}{'bits':<6}{'kind':<14}available")
    for r in rows:
        if r.get("available"):
            print(f"{r['name']:<14}{r['status']:<14}{r['bits']:<6}{r['kind']:<14}yes")
        else:
            print(f"{r['name']:<14}{'-':<14}{'-':<6}{r['module']:<14}NO — {r['reason']}")
    return 0


def cmd_inspect_format(args) -> int:
    fmt = get(args.name)
    print(json.dumps(fmt.describe(), indent=2))
    return 0


def cmd_encode(args) -> int:
    fmt = get(args.name)
    code = fmt.encode(args.value)
    print(f"{args.name}  {args.value}  ->  0x{code:0{fmt.info.bits // 4}X}  ({code})")
    print(f"decodes back to {_fmt_value(fmt.decode(code))}")
    return 0


def cmd_decode(args) -> int:
    fmt = get(args.name)
    code = int(args.code, 0)
    print(f"{args.name}  0x{code:0{fmt.info.bits // 4}X}  ->  {_fmt_value(fmt.decode(code))}")
    return 0


SELF_TEST_VALUES = ("0", "-0", "1", "-1", "0.1", "1.0000001", "-0.999999", "127.5",
                    "1e-40", "1e40")


def cmd_self_test(args) -> int:
    """Smoke test: encode every value, decode it, and check the round-trip bound.

    `domain` counts values the format refuses (EncodeError) — expected for a fixed-point
    format, not a failure. `finite` is the number of round-trips actually checked.
    """
    failures = 0
    print(f"{'format':<14}{'encode':<8}{'domain':<8}{'finite':<8}{'special':<9}status")
    for name in names():
        fmt = get(name)
        enc = dom = finite = special = bad = 0
        for text in SELF_TEST_VALUES:
            x = to_fraction(text)
            try:
                code = fmt.encode(x)
            except BztError:
                dom += 1
                continue
            enc += 1
            back = fmt.decode(code)
            if isinstance(back, str):
                special += 1
                continue
            finite += 1
            if abs(back - x) > (abs(x) if x else Fraction(1)):
                bad += 1
        status = "PASS" if bad == 0 else "FAIL"
        failures += bad
        print(f"{name:<14}{enc:<8}{dom:<8}{finite:<8}{special:<9}{status}")
    for entry in describe_all():
        if not entry.get("available"):
            print(f"{entry['name']:<14}{'-':<8}{'-':<8}{'-':<8}{'-':<9}SKIP — {entry['reason']}")
    return 0 if failures == 0 else 1


def cmd_test(args) -> int:
    try:
        import pytest  # noqa: F401
    except ImportError:
        print("SKIP: pytest is not installed (pip install pytest)", file=sys.stderr)
        return 2
    argv = [str(ROOT / "tests"), "-q"]
    if args.all:
        argv += ["-rs"]
    return pytest.main(argv)


def cmd_benchmark(args) -> int:
    sys.path.insert(0, str(ROOT))
    from benchmarks import accuracy, speed

    out = Path(args.out) if args.out else ROOT / "results"
    out.mkdir(parents=True, exist_ok=True)
    code = 0
    if args.suite in ("accuracy", "all"):
        rows = accuracy.run(out)
        print(f"accuracy: {len(rows)} rows -> {out / 'accuracy.csv'}")
    if args.suite in ("speed", "all"):
        rows = speed.run(out)
        print(f"speed:    {len(rows)} rows -> {out / 'speed.csv'}")
    return code


def cmd_reproduce_report(args) -> int:
    sys.path.insert(0, str(ROOT))
    from benchmarks import report

    out = Path(args.out) if args.out else ROOT / "results"
    out.mkdir(parents=True, exist_ok=True)
    path = report.build(out)
    print(f"report -> {path}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="bzt-ec1", description="BZT-EC1 numeric ecosystem")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("list-modules", help="every registered format and module")
    s.add_argument("--json", action="store_true")
    s.set_defaults(func=cmd_list_modules)

    s = sub.add_parser("inspect-format", help="bit layout, domain, specials, capabilities")
    s.add_argument("name")
    s.set_defaults(func=cmd_inspect_format)

    s = sub.add_parser("encode", help="value -> code")
    s.add_argument("name")
    s.add_argument("value")
    s.set_defaults(func=cmd_encode)

    s = sub.add_parser("decode", help="code -> value")
    s.add_argument("name")
    s.add_argument("code")
    s.set_defaults(func=cmd_decode)

    s = sub.add_parser("self-test", help="smoke test every available format")
    s.set_defaults(func=cmd_self_test)

    s = sub.add_parser("test", help="run the test suite")
    s.add_argument("--all", action="store_true")
    s.set_defaults(func=cmd_test)

    s = sub.add_parser("benchmark", help="run the benchmark suites")
    s.add_argument("--suite", choices=("accuracy", "speed", "all"), default="all")
    s.add_argument("--out")
    s.set_defaults(func=cmd_benchmark)

    s = sub.add_parser("reproduce-report", help="rebuild results/REPORT.md from fresh runs")
    s.add_argument("--out")
    s.set_defaults(func=cmd_reproduce_report)
    return p


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except ModuleUnavailable as exc:
        print(f"unavailable: {exc}", file=sys.stderr)
        return 3
    except BztError as exc:
        print(f"{type(exc).__name__}: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
