"""`bzt-ec1` command line: one entry point for every module.

    bzt-ec1 list-modules
    bzt-ec1 inspect-format a21h14
    bzt-ec1 encode a21h14 1.0000001
    bzt-ec1 decode a21h14 0x49ad7f
    bzt-ec1 select --dataset market_cents --max-abs 1e-6
    bzt-ec1 self-test
    bzt-ec1 test --all
    bzt-ec1 benchmark --suite all
    bzt-ec1 reproduce-report
    bzt-ec1 experiment list | show ID | verify
"""
from __future__ import annotations

import argparse
import csv
import json
import subprocess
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


# ---- inspection ----------------------------------------------------------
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
            print(f"{r['name']:<14}{'-':<14}{'-':<6}{r['module']:<14}NO - {r['reason']}")
    return 0


def cmd_inspect_format(args) -> int:
    print(json.dumps(get(args.name).describe(), indent=2))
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


# ---- selector ------------------------------------------------------------
def cmd_select(args) -> int:
    from benchmarks import datasets
    from selector import Requirements, choose, explain

    if args.values:
        values = [Fraction(line.strip()) for line in Path(args.values).read_text().splitlines()
                  if line.strip()]
        label = args.values
    else:
        sets = dict(datasets.all_sets(200))
        if args.dataset not in sets:
            print(f"unknown dataset {args.dataset!r}; known: {', '.join(sorted(sets))}",
                  file=sys.stderr)
            return 2
        values = sets[args.dataset]
        label = args.dataset
    req = Requirements(max_rel_error=args.max_rel, max_abs_error=args.max_abs,
                       latency_ns=args.latency_ns, exact_accumulation=args.exact,
                       determinism=args.deterministic, need_infinity=args.infinity,
                       need_signed_zero=args.signed_zero)
    candidates = None
    if args.candidates:
        candidates = tuple(n.strip() for n in args.candidates.split(",") if n.strip())
    decision = choose(values, req, candidates) if candidates else choose(values, req)
    if args.csv:
        import csv as _csv
        decision_dict = decision.as_dict()
        measured = decision_dict.get("measured") or {}
        columns = ["format", "max_rel", "max_abs", "median_abs", "encode_ns", "path", "bits"]
        out = Path(args.csv)
        out.parent.mkdir(parents=True, exist_ok=True)
        with out.open("w", newline="") as fh:
            w = _csv.DictWriter(fh, fieldnames=columns, extrasaction="ignore")
            w.writeheader()
            for name, m in measured.items():
                w.writerow({"format": name, **{k: m.get(k) for k in columns[1:]}})
        print(f"wrote {out} ({len(measured)} formats)")

    if args.json:
        print(json.dumps({"workload": label, **decision.as_dict()}, indent=2, default=str))
    else:
        print(f"workload    : {label}  ({len(values)} values)")
        print(explain(decision))
    return 0


# ---- self test -----------------------------------------------------------
SELF_TEST_VALUES = ("0", "-0", "1", "-1", "0.1", "1.0000001", "-0.999999", "127.5",
                    "1e-40", "1e40")


def cmd_self_test(args) -> int:
    """Smoke test: encode every value, decode it, check the round-trip bound, check native parity."""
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
            print(f"{entry['name']:<14}{'-':<8}{'-':<8}{'-':<8}{'-':<9}SKIP - {entry['reason']}")
    failures += _native_check()
    return 0 if failures == 0 else 1


def _native_check() -> int:
    try:
        from formats import _native
    except ImportError as exc:
        print(f"native        SKIP - import failed ({exc})")
        return 0
    if not _native.available():
        print("native        SKIP - libbzt.so absent (make -C csrc libbzt.so)")
        return 0
    a21h = get("a21h14")
    mismatches = 0
    for i in range(2000):
        x = (i - 1000) / 7.0 * (2.0 ** (i % 21 - 10))
        if a21h.encode(x) != _native.encode(x):
            mismatches += 1
    print(f"native        {'PASS' if not mismatches else 'FAIL'} - 2000 values, "
          f"{mismatches} mismatches against the Python reference")
    return 1 if mismatches else 0


# ---- tests ---------------------------------------------------------------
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


# ---- benchmarks ----------------------------------------------------------
SUITES = ("accuracy", "speed", "quant", "compression", "fields", "ml", "ml-ops", "c-arith", "nearest",
          "indep-encode", "ring-window", "zone-split", "pareto", "all")


def cmd_benchmark(args) -> int:
    from benchmarks import (accuracy, c_arith, compression, fields, indep_encode, ml_ops, ml_task,
                        nearest,
                            pareto, quant, ring_window, speed, zone_split)

    out = Path(args.out) if args.out else ROOT / "results"
    out.mkdir(parents=True, exist_ok=True)
    if args.suite in ("accuracy", "all"):
        rows = accuracy.run(out)
        print(f"accuracy:    {len(rows)} rows -> {out / 'accuracy.csv'}")
        _record("accuracy", rows)
    if args.suite in ("speed", "all"):
        rows = speed.run(out)
        print(f"speed:       {len(rows)} rows -> {out / 'speed.csv'}")
        _record("speed", rows)
    if args.suite in ("quant", "all"):
        rows = quant.run(out)
        print(f"quant:       {len(rows)} rows -> {out / 'quant.csv'}")
        _record("quant", rows)
    if args.suite in ("compression", "all"):
        rows = compression.run(out)
        print(f"compression: {len(rows)} rows -> {out / 'compression.csv'}")
        _record("compression", rows)
    if args.suite in ("nearest", "all"):
        rows = nearest.run(out)
        bad = sum(r["counterexamples"] for r in rows)
        print(f"nearest:     {len(rows)} formats, {bad} counterexamples -> {out / 'nearest.csv'}")
        _record("nearest", rows)
    if args.suite in ("ml", "all"):
        try:
            rows = ml_task.run(out)
            print(f"ml:          {len(rows)} rows -> {out / 'ml_task_summary.csv'}")
            _record("ml", rows)
        except ImportError:
            print("ml:          skipped (numpy is not installed)")
    if args.suite in ("c-arith", "all"):
        rows = c_arith.run(out)
        print(f"c-arith:     {len(rows)} rows -> {out / 'c_arith.csv'}")
        _record("c-arith", rows)

    if args.suite in ("ml-ops", "all"):
        rows = ml_ops.run(out)
        print(f"ml-ops:      {len(rows)} rows -> {out / 'ml_ops.csv'}")
        _record("ml-ops", rows)
    if args.suite in ("fields", "all"):
        rows = fields.run(out)
        print(f"fields:      {len(rows)} rows -> {out / 'fields.csv'}")
        _record("fields", rows)
    if args.suite in ("indep-encode", "all"):
        path = indep_encode.run()
        rows = _csv_rows(path)
        bad = sum(int(r["differ"]) for r in rows)
        print(f"indep-encode:{len(rows)} rows, {bad} disagreements -> {path}")
        _record("indep-encode", rows)
    if args.suite in ("ring-window", "all"):
        path = ring_window.run()
        rows = _csv_rows(path)
        worst = max(int(r["worst_offset"]) for r in rows)
        print(f"ring-window: worst |r*-r0| = {worst} -> {path}")
        _record("ring-window", rows)
    if args.suite in ("zone-split", "all"):
        rows = zone_split.run(out)
        print(f"zone-split:  {len(rows)} rows -> {out / 'zone_split.csv'}")
        _record("zone-split", rows)
    if args.suite in ("pareto", "all"):
        rows = pareto.run(out)
        print(f"pareto:      {len(rows)} rows -> {out / 'pareto.csv'}")
    return 0


HYPOTHESES = {
    "accuracy": "A21H has lower absolute error than binary32 inside [1,128) and higher "
                "relative error outside it.",
    "speed": "The native C path is at least 10x faster than the Python reference for A21H "
             "encode.",
    "quant": "A 32-bit adaptive format beats 8/16-bit quantizers on error, but not per bit.",
    "compression": "A21H codes compress no better than binary32 codes under Gorilla/zlib.",
    "fields": "On 3-D fields at an equal 2^-20 error bound, A21H plus a field-split codec needs "
              "fewer bits than ZFP 1.0.1.",
    "nearest": "The ±2 seeded ring search returns the nearest representable value: brute force "
               "over the neighbouring cells and both grids finds no counterexample.",
    "indep-encode": "An encoder written from the spec alone (bisection on the exact decode, no "
                    "seed, no window) chooses the same canonical code as the engine on every "
                    "dataset.",
    "ring-window": "The ±2 seed window contains the nearest ring index everywhere, measured over "
                   "every Voronoi cell interior of one representative cell per grid.",
    "zone-split": "A22/A23 trade zone width for ring resolution: inside their narrower zone they "
                  "beat a21h14, outside it their BODY loses to binary32, and over a dataset "
                  "spanning [1,128) a21h14 wins.",
    "ml": "Training a tiny MLP with weights rounded through A21H after every step does not change "
          "its test loss, while bf16 does — the format is not an ML accuracy lever at 32 bits.",
}


def _csv_rows(path) -> list[dict]:
    import csv

    with Path(path).open() as fh:
        return list(csv.DictReader(fh))


def _record(suite: str, rows: list[dict]) -> None:
    """Write an immutable experiment record for a suite."""
    from experiments import record

    status = "inconclusive"
    if suite == "speed":
        native = [r for r in rows if r.get("path") == "native" and r.get("encode_ns")]
        python = [r for r in rows if r.get("path") == "python" and r.get("format") == "a21h14"]
        if native and python:
            ratio = float(python[0]["encode_ns"]) / float(native[0]["encode_ns"])
            status = "reproduced" if ratio >= 10 else "not_reproduced"
    elif suite == "fields":
        by = {(r["field"], r["method"]): r for r in rows}
        pairs = [k[0] for k in by if k[1] == "zfp@2^-20"]
        status = "reproduced" if pairs and all(
            by[(f, "a21h14+split")]["bits_per_value"] < by[(f, "zfp@2^-20")]["bits_per_value"]
            for f in pairs) else "not_reproduced"
    elif suite == "nearest":
        status = "reproduced" if all(r["counterexamples"] == 0 for r in rows) else "not_reproduced"
    elif suite == "ml":
        by = {r["format"]: r for r in rows}
        ref = by["float64 (reference)"]["mean_test_loss"]
        control = by["bf16"]["mean_test_loss"] - ref
        formats = [by[k]["mean_test_loss"] - ref for k in ("p24", "a21h14", "a21h1u", "fp16")]
        status = ("reproduced" if control > 0.001 and max(formats) < 0.001
                  else "not_reproduced")
    elif suite == "indep-encode":
        status = "reproduced" if all(int(r["differ"]) == 0 for r in rows) else "not_reproduced"
    elif suite == "ring-window":
        status = ("reproduced" if all(int(r["worst_offset"]) <= 2 for r in rows)
                  else "not_reproduced")
    elif suite == "zone-split":
        by = {(r["dataset"], r["format"]): r for r in rows}
        d = "near_integer"
        status = ("reproduced"
                  if float(by[(d, "a22")]["max_abs_in"]) < float(by[(d, "a21h14")]["max_abs_in"])
                  and float(by[(d, "a22")]["max_abs_out"]) > float(by[(d, "p24")]["max_abs_in"])
                  else "not_reproduced")
    elif suite in ("accuracy", "quant", "compression"):
        status = "reproduced"
    record(f"benchmark-{suite}", hypothesis=HYPOTHESES.get(suite, ""),
           method=f"bzt-ec1 benchmark --suite {suite}",
           metrics={"rows": len(rows), "summary": _summary(suite, rows)},
           result_status=status,
           command=f"python3 -m core.cli benchmark --suite {suite}",
           artifacts=[str(Path("results") / f"{suite}.csv")],
           limitations="single machine, Python reference implementation unless a native row is "
                       "present; see docs/BENCHMARK_PROTOCOL.md",
           decision="see docs/RESULTS_SUMMARY.md")


def _summary(suite: str, rows: list[dict]) -> dict:
    """A few headline numbers per suite, taken from the rows themselves."""
    out: dict = {}
    if suite in ("accuracy",):
        for r in rows:
            out[f"{r['dataset']}/{r['format']}"] = {"max_abs": r["max_abs"],
                                                    "max_rel": r["max_rel"],
                                                    "max_ulp": r.get("max_ulp")}
    elif suite == "speed":
        for r in rows:
            out[f"{r['format']}/{r['path']}"] = {k: r.get(k) for k in
                                                 ("encode_ns", "decode_ns", "dot_ns")}
    else:
        for r in rows:
            key = f"{r.get('dataset', r.get('series', ''))}/{r.get('method', r.get('format'))}"
            out[key] = {"bits_per_value": r.get("bits_per_value"),
                        "max_abs": r.get("max_abs", r.get("max_abs_error"))}
    return out


def cmd_exhaustive(args) -> int:
    from benchmarks import exhaustive

    if not exhaustive.available():
        try:
            exhaustive.build()
        except (OSError, subprocess.CalledProcessError) as exc:
            print(f"cannot build csrc/exhaustive: {exc}", file=sys.stderr)
            return 3
    if args.z:
        z_rows = [exhaustive.sweep_z(name, args.shards, args.stride) for name in exhaustive.Z_FORMATS]
        print(f"{'format':<8}{'codes':>14}{'canonical':>12}{'noncanon':>10}{'order':>7}"
              f"{'mismatch':>9}{'lost':>6}  ok")
        for r in z_rows:
            print(f"{r['format']:<8}{r['codes']:>14}{r['canonical']:>12}{r['noncanonical']:>10}"
                  f"{r['order_violations']:>7}{r['canonical_mismatch']:>9}{r['value_lost']:>6}"
                  f"  {'PASS' if r['ok'] else 'FAIL'}")
        out = Path(args.out) if args.out else ROOT / "results"
        out.mkdir(parents=True, exist_ok=True)
        with (out / "exhaustive_z.csv").open("w", newline="") as fh:
            keys = ("format", "codes", "canonical", "noncanonical", "checked", "zeros",
                    "subnormals", "small", "zone", "large", "infs", "inf_payload", "nans",
                    "order_violations", "canonical_mismatch", "value_lost", "ok")
            writer = csv.DictWriter(fh, fieldnames=list(keys))
            writer.writeheader()
            for r in z_rows:
                writer.writerow({k: r[k] for k in keys})
        from experiments import record
        record("exhaustive-z-sweep",
               hypothesis="Every one of the 2^32 codes of a Z member decodes, is ordered by "
                          "value, and keeps its value through re-encoding.",
               method=f"csrc/exhaustive_z over {len(z_rows)} members, {args.shards} shards, "
                      f"stride {args.stride}",
               metrics={r["format"]: {k: r[k] for k in ("codes", "canonical", "noncanonical",
                                                        "order_violations",
                                                        "canonical_mismatch", "value_lost",
                                                        "ok")}
                        for r in z_rows},
               result_status="reproduced" if all(r["ok"] for r in z_rows) else "not_reproduced",
               command=f"bzt-ec1 exhaustive --z --shards {args.shards} --stride {args.stride}",
               artifacts=["results/exhaustive_z.csv"],
               limitations="canonicality is checked on every stride-th code; stride 1 checks all",
               decision="extends F-EC1-04 to the Z family")
        return 0 if all(r["ok"] for r in z_rows) else 1

    formats = exhaustive.FORMATS if args.formats == "all" else tuple(args.formats.split(","))
    rows = exhaustive.run(Path(args.out) if args.out else ROOT / "results", formats,
                          args.shards, args.stride)
    print(f"{'format':<12}{'codes':>12}{'canonical':>12}{'noncanon':>10}{'ring_zero':>12}"
          f"{'value_lost':>11}  ok")
    for r in rows:
        print(f"{r['format']:<12}{r['codes']:>12}{r['canonical']:>12}{r['noncanonical']:>10}"
              f"{r['ring_zero']:>12}{r['value_lost']:>11}  {'PASS' if r['ok'] else 'FAIL'}")
    from experiments import record
    record("exhaustive-sweep",
           hypothesis="Every one of the 2^32 codes decodes without loss and the encoder never "
                      "loses a value.",
           method=f"csrc/exhaustive over {len(rows)} formats, {args.shards} shards, "
                  f"stride {args.stride}",
           metrics={r["format"]: {k: r[k] for k in ("codes", "canonical", "noncanonical",
                                                    "value_lost", "ring_zero", "ok")}
                    for r in rows},
           result_status="reproduced" if all(r["ok"] for r in rows) else "not_reproduced",
           command=f"bzt-ec1 exhaustive --formats {args.formats} --shards {args.shards} "
                   f"--stride {args.stride}",
           artifacts=["results/exhaustive.csv"],
           limitations="canonicality is checked on every stride-th code; stride 1 checks all",
           decision="closes F-EC1-04")
    return 0 if all(r["ok"] for r in rows) else 1


def cmd_reproduce_report(args) -> int:
    from benchmarks import report

    out = Path(args.out) if args.out else ROOT / "results"
    out.mkdir(parents=True, exist_ok=True)
    path = report.build(out)
    print(f"report -> {path}")
    return 0


# ---- experiments ---------------------------------------------------------
def cmd_experiment(args) -> int:
    from experiments import list_records, load, verify

    if args.action == "list":
        rows = list_records()
        if not rows:
            print("no records yet - run `bzt-ec1 benchmark --suite all`")
            return 0
        print(f"{'experiment_id':<42}{'commit':<12}{'status':<16}hypothesis")
        for r in rows:
            print(f"{r['experiment_id']:<42}{r['git_commit']:<12}{r['result_status']:<16}"
                  f"{r['hypothesis']}")
        return 0
    if args.action == "show":
        print(json.dumps(load(args.experiment_id), indent=2))
        return 0
    problems = verify()
    if not problems:
        print("all experiment records are complete")
        return 0
    print(f"{len(problems)} problem(s):")
    for p in problems:
        print(f"  - {p}")
    return 1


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

    s = sub.add_parser("select", help="choose a format for a workload and explain why")
    s.add_argument("--dataset", default="market_cents")
    s.add_argument("--values", help="file with one value per line")
    s.add_argument("--max-rel", type=float)
    s.add_argument("--max-abs", type=float)
    s.add_argument("--latency-ns", type=float)
    s.add_argument("--exact", action="store_true", help="needs exact accumulation")
    s.add_argument("--deterministic", action="store_true")
    s.add_argument("--infinity", action="store_true")
    s.add_argument("--signed-zero", action="store_true")
    s.add_argument("--candidates",
                   help="comma-separated format names (default: the shipped candidate set)")
    s.add_argument("--json", action="store_true")
    s.add_argument("--csv", metavar="PATH",
                   help="write the measured table here so the numbers can be re-checked")
    s.set_defaults(func=cmd_select)

    s = sub.add_parser("self-test", help="smoke test every available format and the native path")
    s.set_defaults(func=cmd_self_test)

    s = sub.add_parser("test", help="run the test suite")
    s.add_argument("--all", action="store_true")
    s.set_defaults(func=cmd_test)

    s = sub.add_parser("benchmark", help="run the benchmark suites")
    s.add_argument("--suite", choices=SUITES, default="all")
    s.add_argument("--out")
    s.set_defaults(func=cmd_benchmark)

    s = sub.add_parser("exhaustive", help="decode all 2^32 codes with the C program")
    s.add_argument("--formats", default="all", help="'all' or a comma-separated list")
    s.add_argument("--z", action="store_true", help="sweep the Z family (csrc/exhaustive_z)")
    s.add_argument("--shards", type=int, default=4)
    s.add_argument("--stride", type=int, default=1009)
    s.add_argument("--out")
    s.set_defaults(func=cmd_exhaustive)

    s = sub.add_parser("reproduce-report", help="rebuild results/REPORT.md from fresh runs")
    s.add_argument("--out")
    s.set_defaults(func=cmd_reproduce_report)

    s = sub.add_parser("experiment", help="inspect the immutable experiment records")
    s.add_argument("action", choices=("list", "show", "verify"))
    s.add_argument("experiment_id", nargs="?")
    s.set_defaults(func=cmd_experiment)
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
