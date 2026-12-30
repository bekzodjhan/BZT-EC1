"""Phase 1 of the execution roadmap: one normative spec, deterministic generated artifacts.

    python3 tools/spec_gen.py            # write generated/ and spec/golden_vectors.csv
    python3 tools/spec_gen.py --check    # verify the tree is fresh, exit 1 otherwise

`spec/a21h14.json` is the single source of truth for the layout. This tool validates it, then
emits the constants for Python and C, plus the golden vectors, each carrying the SHA-256 of the
spec it came from. Nothing here reads the engine: the constants come from the spec, and the
*test* (`tests/test_spec_generated.py`) is what checks the engine and the C library agree with
them. A generator that took its numbers from the implementation would prove nothing.

Validation is hand-written on purpose: `jsonschema` is not a dependency of this project (the core
must install on Termux with pytest alone), and the checks below are the ones the roadmap asks for
— overlapping fields, duplicate names, masks that leave the word, widths that disagree with the
bit numbers.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
SPEC = ROOT / "spec" / "a21h14.json"
GENERATED = ROOT / "generated"
GOLDEN = ROOT / "spec" / "golden_vectors.csv"

BITS = 32


class SpecError(Exception):
    pass


def load() -> tuple[dict, str]:
    raw = SPEC.read_bytes()
    spec = json.loads(raw)
    return spec, hashlib.sha256(raw).hexdigest()


def validate(spec: dict) -> None:
    def fail(msg: str):
        raise SpecError(msg)

    for key in ("spec_version", "generator_version", "format", "fields", "classes", "body",
                "ring", "zone", "rounding", "order", "k_scale", "specials"):
        if key not in spec:
            fail(f"missing section {key!r}")
    if spec["format"]["bits"] != BITS:
        fail(f"format.bits is {spec['format']['bits']}, the generator emits {BITS}-bit words")

    # fields: unique names, inside the word, no overlap, together they tile [0, bits)
    seen: dict[str, tuple[int, int]] = {}
    for field in spec["fields"]:
        for key in ("name", "hi", "lo"):
            if key not in field:
                fail(f"field {field!r} is missing {key!r}")
        name, hi, lo = field["name"], field["hi"], field["lo"]
        if name in seen:
            fail(f"duplicate field name {name!r}")
        if not 0 <= lo <= hi < BITS:
            fail(f"field {name!r} spans {lo}..{hi}, outside 0..{BITS - 1}")
        seen[name] = (hi, lo)
    covered: set[int] = set()
    for name, (hi, lo) in seen.items():
        bits = set(range(lo, hi + 1))
        if covered & bits:
            fail(f"field {name!r} overlaps {sorted(covered & bits)}")
        covered |= bits
    if covered != set(range(BITS)):
        fail(f"fields do not cover all {BITS} bits: missing {sorted(set(range(BITS)) - covered)}")

    # class payloads must fit exactly after the class bits
    class_hi, class_lo = seen["class"]
    payload_bits = class_lo                                   # bits 0..class_lo-1
    for section in ("body", "ring"):
        for field in ("E", "m") if section == "body" else ("n", "r"):
            hi, lo = spec[section][field]["hi"], spec[section][field]["lo"]
            if hi >= payload_bits:
                fail(f"{section}.{field} reaches bit {hi}, but the payload ends at {payload_bits - 1}")
            width = hi - lo + 1
            declared = spec[section][field].get("bits")
            if declared is not None and declared != width:
                fail(f"{section}.{field} says {declared} bits but spans {lo}..{hi} ({width})")
    body, ring = spec["body"], spec["ring"]

    def tiles(section: str, names: tuple[str, ...]) -> None:
        """The section's fields must cover bits 0..payload-1 exactly once, in order."""
        covered_local: set[int] = set()
        for name in names:
            hi, lo = spec[section][name]["hi"], spec[section][name]["lo"]
            bits = set(range(lo, hi + 1))
            if covered_local & bits:
                fail(f"{section} fields overlap at {sorted(covered_local & bits)}")
            covered_local |= bits
        want = set(range(payload_bits))
        if covered_local != want:
            fail(f"{section} fields do not tile the {payload_bits}-bit payload: "
                 f"missing {sorted(want - covered_local)}, extra {sorted(covered_local - want)}")

    tiles("body", ("E", "m"))
    tiles("ring", ("n", "r"))
    n_bits = ring["n"]["hi"] - ring["n"]["lo"] + 1
    r_bits = ring["r"]["hi"] - ring["r"]["lo"] + 1
    E_bits = body["E"]["hi"] - body["E"]["lo"] + 1
    m_bits = body["m"]["hi"] - body["m"]["lo"] + 1
    if body["E"]["bias"] != (1 << (E_bits - 1)) - 1:
        fail(f"body.E bias {body['E']['bias']} is not 2^(E-1)-1 for {E_bits} exponent bits")
    if body["E"]["reserved"] != (1 << E_bits) - 1:
        fail(f"body.E reserved {body['E']['reserved']} is not all-ones for {E_bits} bits")
    if spec["k_scale"]["value"] != body["E"]["bias"] + m_bits:
        fail("k_scale must equal bias + M")
    if ring["hull_shift_bits"] >= r_bits - 1:
        fail("hull_shift_bits leaves no mantissa bits in a half-cell")
    zone = spec["zone"]
    if zone["hi"] != 1 << n_bits:
        fail(f"zone.hi {zone['hi']} is not 2^N for N = {n_bits}")
    if (1 << n_bits) - 1 != ring["n"]["max_canonical"]:
        fail("ring.n.max_canonical must be 2^N - 1")


def constants(spec: dict) -> dict:
    body, ring, classes = spec["body"], spec["ring"], spec["classes"]
    E_bits = body["E"]["hi"] - body["E"]["lo"] + 1
    M = body["m"]["hi"] - body["m"]["lo"] + 1
    N = ring["n"]["hi"] - ring["n"]["lo"] + 1
    F = ring["r"]["hi"] - ring["r"]["lo"] + 1
    shift = spec["fields"][1]["lo"]                 # the class field's low bit
    payload = (1 << shift) - 1
    def mask(hi: int, lo: int) -> int:
        return ((1 << (hi - lo + 1)) - 1) << lo
    return {
        "FORMAT_ID": spec["format"]["id"],
        "SEMANTIC_VERSION": spec["format"]["semantic_version"],
        "BITS": spec["format"]["bits"],
        "CLASS_SHIFT": shift,
        "E_BITS": E_bits,
        "M": M,
        "N": N,
        "F": F,
        "BIAS": body["E"]["bias"],
        "EMAX": body["E"]["reserved"],
        "K_SCALE": spec["k_scale"]["value"],
        "HULL_SHIFT_BITS": ring["hull_shift_bits"],
        "HULL_LEVELS": 1 << ring["hull_shift_bits"],
        "HULL_MANTISSA_BITS": F - 1 - ring["hull_shift_bits"],
        "CLASS_HULL": classes["hull"],
        "CLASS_BODY": classes["body"],
        "CLASS_UNIFORM": classes["uniform"],
        "CLASS_NAN": classes["nan"],
        "CANON_INF": (classes["body"] << shift) | (body["E"]["reserved"] << M),
        "CANON_NAN": (1 << (BITS - 1)) - 1,
        "ZONE_LO": spec["zone"]["lo"],
        "ZONE_HI": spec["zone"]["hi"],
        "N_MAX_CANONICAL": ring["n"]["max_canonical"],
        "SIGN_MASK": 1 << (spec["format"]["bits"] - 1),
        "CLASS_MASK": mask(*seen_class) if (seen_class := (spec["fields"][1]["hi"],
                                                          spec["fields"][1]["lo"])) else 0,
        "PAYLOAD_MASK": payload,
        "N_MASK": mask(ring["n"]["hi"], ring["n"]["lo"]),
        "R_MASK": mask(ring["r"]["hi"], ring["r"]["lo"]),
        "E_MASK": mask(body["E"]["hi"], body["E"]["lo"]),
        "M_MASK": mask(body["m"]["hi"], body["m"]["lo"]),
        "HEADER": f'generated from spec/a21h14.json (sha256 {{hash}}), generator version '
                  f'{spec["generator_version"]} — do not edit',
    }


def emit_python(c: dict, spec_hash: str) -> str:
    lines = [f'"""{c["HEADER"].format(hash=spec_hash)}."""', "", "# flake8: noqa"]
    for key, value in c.items():
        if key == "HEADER":
            continue
        lines.append(f"{key} = {value!r}" if isinstance(value, str) else f"{key} = {value}")
    lines.append("")
    return "\n".join(lines)


def emit_c(c: dict, spec_hash: str) -> str:
    lines = [f"/* {c['HEADER'].format(hash=spec_hash)}. */",
             "#ifndef BZT_A21H14_LAYOUT_H", "#define BZT_A21H14_LAYOUT_H", ""]
    for key, value in c.items():
        if key in ("HEADER", "FORMAT_ID", "SEMANTIC_VERSION"):
            continue
        if isinstance(value, str):
            continue
        if key.endswith("_MASK") or key.startswith("CANON"):
            lines.append(f"#define BZT_{key} 0x{value:08X}u")
        else:
            lines.append(f"#define BZT_{key} {value}u")
    lines += ["", "#endif", ""]
    return "\n".join(lines)


# ---------------------------------------------------------------- golden vectors
def spec_codes(c: dict) -> list[dict]:
    """The codes the *spec* determines without any search: specials, integers, grid points.

    Everything here is derived from the constants above, so a regression in the engine shows up as
    a mismatch rather than as a new baseline.
    """
    body, hull, uniform = c["CLASS_BODY"], c["CLASS_HULL"], c["CLASS_UNIFORM"]
    shift, M, N, F = c["CLASS_SHIFT"], c["M"], c["N"], c["F"]
    inf = (body << shift) | (c["EMAX"] << M)
    rows = [
        ("canonical +0", "0.0", body << shift, "zero", "spec"),
        ("canonical -0", "-0.0", (1 << 31) | (body << shift), "zero", "spec"),
        ("canonical +inf", "inf", inf, "inf", "spec"),
        ("canonical -inf", "-inf", (1 << 31) | inf, "inf", "spec"),
        ("canonical nan", "nan", c["CANON_NAN"], "nan", "spec"),
        ("min subnormal", repr(2.0 ** -(c["K_SCALE"] - 1)), (body << shift) | 1, "subnormal", "spec"),
        ("max finite", repr((2.0 - 2.0 ** -M) * 2.0 ** ((1 << c["E_BITS"]) - 2 - c["BIAS"])),
         (body << shift) | ((c["EMAX"] - 1) << M) | ((1 << M) - 1), "max-finite", "spec"),
    ]
    for integer in (1, 2, 3, 127):
        rows.append((f"integer {integer}", repr(float(integer)), (hull << shift) | (integer << F),
                     "integer", "spec"))
    # 1.5 is exact in BODY *and* on the uniform grid; the tie rule keeps the lower class rank,
    # so the canonical code is BODY with m = 2^(M-1) — a worked example of the tie rule itself.
    one_plus_half = 1.0 + 0.5
    rows.append(("exact in two classes: 1.5", repr(one_plus_half),
                 (body << shift) | (c["BIAS"] << M) | (1 << (M - 1)), "class-tie", "spec"))
    # near the cell centre the hull is at its coarsest (step 2^-18), so a value one uniform step
    # off 1.5 can only be carried by the uniform grid: the hull's rank is lower but its error is
    # 16x larger, and the rule is "smallest error first".
    rows.append(("uniform grid only: 1.5 + 2^-22", repr(1.5 + 2.0 ** -F),
                 (uniform << shift) | (1 << F) | (1 << (F - 1)) | 1, "uniform", "spec"))
    rows.append(("overflow", "1e39", inf, "overflow", "spec"))
    rows.append(("underflow", repr(2.0 ** -400), body << shift, "underflow", "spec"))
    rows.append(("integer -1", "-1.0", (1 << 31) | (hull << shift) | (1 << F), "integer", "spec"))
    return [{"name": name, "input": inp, "expected_code": code, "class": cls, "source": src}
            for name, inp, code, cls, src in rows]


def emit_golden(c: dict, spec_hash: str) -> str:
    # the provenance line is a comment; the header line is not, so a plain csv reader works
    lines = [f"# {c['HEADER'].format(hash=spec_hash)}",
             "name,input,expected_code,class,source,decode_selfcheck"]
    import math

    for row in spec_codes(c):
        value = float(row["input"].replace("inf", "inf").replace("nan", "nan"))
        if math.isnan(value):
            check = "nan"
        else:
            # decode the spec's own code with the spec's own rule — a second, independent path
            check = repr(_spec_decode(c, row["expected_code"]))
        lines.append(f"{row['name']},{row['input']},0x{row['expected_code']:08x},"
                     f"{row['class']},{row['source']},{check}")
    return "\n".join(lines) + "\n"


def _spec_decode(c: dict, code: int) -> float:
    """Decode using only the generated constants and the spec's formulas."""
    shift, M, N, F = c["CLASS_SHIFT"], c["M"], c["N"], c["F"]
    sign = -1.0 if code >> 31 else 1.0
    cls = (code >> shift) & 3
    payload = code & ((1 << shift) - 1)
    if cls == c["CLASS_NAN"]:
        return float("nan")
    if cls == c["CLASS_BODY"]:
        E = payload >> M
        m = payload & ((1 << M) - 1)
        if E == c["EMAX"]:
            return sign * float("inf")
        if E == 0:
            return sign * (m / 2.0 ** M) * 2.0 ** (1 - c["BIAS"])
        return sign * 2.0 ** (E - c["BIAS"]) * (1.0 + m / 2.0 ** M)
    n = payload >> F
    r = payload & ((1 << F) - 1)
    if cls == c["CLASS_UNIFORM"]:
        u = r / 2.0 ** F
    else:
        K = F - 1
        side = r >> K
        j = (1 << K) - 1 - (r - (1 << K)) if side else r
        g = (c["HULL_LEVELS"] - 1) - (j >> c["HULL_MANTISSA_BITS"])
        m = j & ((1 << c["HULL_MANTISSA_BITS"]) - 1)
        if r == 0:
            u = 0.0
        else:
            d = ((1 << c["HULL_MANTISSA_BITS"]) + m) * 2.0 ** -(g + 2 + c["HULL_MANTISSA_BITS"])
            u = 1.0 - d if side else d
    return sign * (n + u)


def outputs(spec: dict, spec_hash: str) -> dict[pathlib.Path, str]:
    c = constants(spec)
    return {
        GENERATED / "a21h14_layout.py": emit_python(c, spec_hash),
        GENERATED / "a21h14_layout.h": emit_c(c, spec_hash),
        GOLDEN: emit_golden(c, spec_hash),
    }


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    args = ap.parse_args()

    spec, spec_hash = load()
    try:
        validate(spec)
    except SpecError as exc:
        print(f"spec invalid: {exc}")
        return 1

    files = outputs(spec, spec_hash)
    if args.check:
        stale = [p for p, text in files.items()
                 if not p.exists() or p.read_text() != text]
        for path in stale:
            print(f"stale: {path.relative_to(ROOT)}")
        print("fresh" if not stale else f"{len(stale)} stale file(s); run python3 tools/spec_gen.py")
        return 1 if stale else 0

    for path, text in files.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        print(f"wrote {path.relative_to(ROOT)}")
    print(f"spec sha256: {spec_hash}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
