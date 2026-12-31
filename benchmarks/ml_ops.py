"""Tensor operations in the format: what a numeric format does to a model's inner loops.

`ml_task.py` asks whether a format changes what a network *learns*. This suite asks the narrower,
more reproducible question: how much error does the format add inside the operations a network is
made of, and does that error grow with the size of the tensor.

Four experiments, each against an exact rational reference:

    dot        -- a dot product of length 16 .. 4096, exact accumulation vs per-step rounding
    matmul     -- 32x32 x 32x32, in-format multiply-add vs float64
    softmax    -- logits at three scales, with and without the max-subtraction
    accumulate -- 10,000 small gradients summed onto a large lead value

Every row carries the relative error against the exact value, so a claim about "exact
accumulation" has to show up as a number, not as a sentence.
"""
from __future__ import annotations

import csv
import math
import random
import struct
from fractions import Fraction
from pathlib import Path

import modules  # noqa: F401
from core import get

DOT_LENGTHS = (16, 64, 256, 1024, 4096)
MATMUL_N = 32
ACCUM_STEPS = 10_000
ACCUM_LEAD = 1.0e3
ACCUM_STEP = 1.0e-3
SOFTMAX_SCALES = (1.0, 10.0, 100.0)
Z = "z128"


def _pairs(n: int, rng: random.Random):
    return ([rng.gauss(0, 1) for _ in range(n)], [rng.gauss(0, 1) for _ in range(n)])


def _codes(fmt, values):
    return [fmt.encode(v) for v in values]


def _decoded(fmt, codes):
    return [Fraction(fmt.to_float(c)) for c in codes]


def _rel(err, exact):
    if exact == 0:
        return float("inf") if err != 0 else 0.0
    return float(abs(err) / abs(exact))


def _f32_naive(xs, ys) -> float:
    """Sequential float32 accumulation: the loop a naive kernel compiles to."""
    acc = 0.0
    for x, y in zip(xs, ys):
        acc = float(_f32(acc + _f32(x * y)))
    return acc


def _f32(value) -> float:
    """Round to binary32 with struct, so the suite needs no numpy."""
    return struct.unpack("<f", struct.pack("<f", value))[0]


def _f16(value) -> float:
    return struct.unpack("<e", struct.pack("<e", value))[0]


def _f32_pairwise(xs, ys) -> float:
    """Blocked accumulation in binary32: what a vectorised kernel approximates to."""
    products = [_f32(x * y) for x, y in zip(xs, ys)]
    while len(products) > 1:
        nxt = []
        for i in range(0, len(products) - 1, 2):
            nxt.append(_f32(products[i] + products[i + 1]))
        if len(products) % 2:
            nxt.append(products[-1])
        products = nxt
    return products[0] if products else 0.0


def dot_sweep() -> list[dict]:
    rows = []
    z = get(Z)
    for n in DOT_LENGTHS:
        rng = random.Random(1000 + n)
        xs, ys = _pairs(n, rng)
        cx, cy = _codes(z, xs), _codes(z, ys)
        dx, dy = _decoded(z, cx), _decoded(z, cy)
        exact = sum((a * b for a, b in zip(dx, dy)), Fraction(0))

        exact_code = z.dot(cx, cy)
        rows.append({"experiment": "dot", "format": Z, "n": n, "variant": "exact accumulation",
                     "rel_error": _rel(Fraction(z.to_float(exact_code)) - exact, exact)})
        if n <= 256:
            naive_code = z.dot_naive(cx, cy)
            rows.append({"experiment": "dot", "format": Z, "n": n, "variant": "per-step rounding",
                         "rel_error": _rel(Fraction(z.to_float(naive_code)) - exact, exact)})

        # float32 in the same loop shape, on the same decoded operands
        fx = [float(v) for v in dx]
        fy = [float(v) for v in dy]
        rows.append({"experiment": "dot", "format": "p24", "n": n, "variant": "sequential float32",
                     "rel_error": _rel(Fraction(_f32_naive(fx, fy)) - exact, exact)})
        pairwise = _f32_pairwise(fx, fy)
        rows.append({"experiment": "dot", "format": "p24", "n": n, "variant": "float32 pairwise",
                     "rel_error": _rel(Fraction(pairwise) - exact, exact)})
        h = [float(_f16(v)) for v in fx]
        g = [float(_f16(v)) for v in fy]
        rows.append({"experiment": "dot", "format": "fp16", "n": n, "variant": "sequential fp16",
                     "rel_error": _rel(Fraction(_f32_naive(h, g)) - exact, exact)})
    return rows


def matmul() -> list[dict]:
    """32x32 by 32x32: small enough to run the Z dot exactly, large enough to matter."""
    rows = []
    z = get(Z)
    rng = random.Random(2024)
    scale = 1.0 / math.sqrt(MATMUL_N)
    a = [[rng.gauss(0, scale) for _ in range(MATMUL_N)] for _ in range(MATMUL_N)]
    b = [[rng.gauss(0, scale) for _ in range(MATMUL_N)] for _ in range(MATMUL_N)]
    ref = [[sum(a[i][k] * b[k][j] for k in range(MATMUL_N)) for j in range(MATMUL_N)]
           for i in range(MATMUL_N)]

    ca = [[z.encode(v) for v in row] for row in a]
    cb = [[z.encode(v) for v in row] for row in b]
    da = [[Fraction(z.to_float(c)) for c in row] for row in ca]
    db = [[Fraction(z.to_float(c)) for c in row] for row in cb]
    exact = [[sum(da[i][k] * db[k][j] for k in range(MATMUL_N)) for j in range(MATMUL_N)]
             for i in range(MATMUL_N)]

    def report(label, variant, values):
        errs = [abs(Fraction(values[i][j]) - exact[i][j])
                for i in range(MATMUL_N) for j in range(MATMUL_N)]
        denom = [abs(exact[i][j]) for i in range(MATMUL_N) for j in range(MATMUL_N)]
        rows.append({"experiment": "matmul", "format": label, "n": MATMUL_N, "variant": variant,
                     "max_abs_error": float(max(errs)),
                     "max_rel_error": float(max(float(e / d) for e, d in zip(errs, denom)
                                                if d != 0))})

    report("float64", "float64 multiply-add (not exact)", ref)
    f32 = [[sum(_f32(_f32(a[i][k] * b[k][j])) for k in range(MATMUL_N))
            for j in range(MATMUL_N)] for i in range(MATMUL_N)]
    report("p24", "sequential float32", f32)

    exact_codes = [[z.dot(ca[i], [cb[k][j] for k in range(MATMUL_N)])
                    for j in range(MATMUL_N)] for i in range(MATMUL_N)]
    report(Z, "exact accumulation, one rounding",
           [[z.to_float(exact_codes[i][j]) for j in range(MATMUL_N)] for i in range(MATMUL_N)])
    return rows


def softmax() -> list[dict]:
    """Does the max-subtraction matter? Two things can go wrong: accuracy and overflow."""
    rows = []
    z = get(Z)
    rng = random.Random(555)
    for scale in SOFTMAX_SCALES:
        logits = [rng.gauss(0, scale) for _ in range(64)]
        values = [z.to_float(z.encode(v)) for v in logits]
        top = max(values)
        reference = [math.exp(v - top) for v in values]
        total_ref = sum(reference)
        ref = [e / total_ref for e in reference]

        def report(variant, probs, overflow):
            bad = sum(1 for p in probs if not math.isfinite(p))
            finite = [abs(p - r) for p, r in zip(probs, ref) if math.isfinite(p)]
            rows.append({"experiment": "softmax", "format": Z, "n": len(logits),
                         "variant": variant,
                         "max_abs_error": max(finite) if finite and not bad else float("nan"),
                         "overflow": overflow, "nonfinite": bad})

        # stable: subtract the max, exponentiate, exact sum, one division per element
        ecodes = [z.encode(math.exp(v - top)) for v in values]
        total = z.sum(ecodes)
        report("max-subtracted", [z.to_float(z.div(c, total)) for c in ecodes], 0)

        # no max subtraction: exp(v) can overflow, and the sum inherits it
        raw = [z.encode(math.exp(v)) if v < 709.0 else z.encode(float("inf")) for v in values]
        overflow = int(any(z.to_float(c) == float("inf") for c in raw))
        total_raw = z.sum(raw)
        report("no max subtraction", [z.to_float(z.div(c, total_raw)) for c in raw], overflow)
    return rows


def accumulate() -> list[dict]:
    """10,000 increments of ~1e-3 summed onto 1e3: does the accumulator keep them?

    Reporting relative error against the total hides the failure: a lost increment is 1e-8 of the
    total but 100% of the increment. The interesting column is `lost_increment`, the share of the
    summed increments that disappeared.
    """
    rows = []
    z = get(Z)
    rng = random.Random(31)
    steps = [rng.gauss(0, ACCUM_STEP) for _ in range(ACCUM_STEPS)]
    exact = Fraction(ACCUM_LEAD) + sum((Fraction(s) for s in steps), Fraction(0))
    increment = sum((Fraction(s) for s in steps), Fraction(0))

    def report(label, variant, value):
        got = Fraction(value)
        rows.append({"experiment": "accumulate", "format": label, "n": ACCUM_STEPS,
                     "variant": variant,
                     "rel_error": _rel(got - exact, exact),
                     "lost_increment": _rel(got - exact, increment)})

    acc = ACCUM_LEAD
    for s in steps:
        acc = acc + s
    report("float64", "sequential float64", acc)

    acc = ACCUM_LEAD
    for s in steps:
        acc = _f32(acc + _f32(s))
    report("p24", "sequential float32", acc)

    codes = [z.encode(ACCUM_LEAD)] + _codes(z, steps)
    naive = codes[0]
    for c in codes[1:]:
        naive = z.add(naive, c)
    report(Z, "per-step rounding", z.to_float(naive))
    report(Z, "exact accumulation", z.to_float(z.sum(codes)))

    # the same loop written as acc = fma(step, 1, acc): one rounding per step instead of two
    fused = codes[0]
    one = z.encode(1.0)
    for c in codes[1:]:
        fused = z.fma(c, one, fused)
    report(Z, "per-step fma", z.to_float(fused))
    return rows


def fma_loop() -> list[dict]:
    """Does fma fix error accumulation? Measured against the exact total of the same products.

    Three ways to run the same 10,000-term inner loop onto a lead value:

        add(mul(g, h), acc)   -- two roundings per step
        fma(g, h, acc)        -- one rounding per step
        sum of the products   -- one rounding at the very end

    The result is the honest answer to "is fma the lever for accumulation": it is not. The first two
    produce the same total to the last bit, because what a 10,000-step loop loses is the *accumulator*
    rounding, which fma still does; only not rounding the accumulator at all (the third row) moves
    the error. fma is worth defining for scalar cancellation (`tests/test_fma.py` measures 1999-2000
    of 2000 triples where it beats mul-then-add), not for accumulation.
    """
    rows = []
    z = get(Z)
    rng = random.Random(77)
    products = [(rng.gauss(0, 1), rng.gauss(0, 0.02)) for _ in range(ACCUM_STEPS)]
    exact = Fraction(ACCUM_LEAD)
    codes: list[tuple[int, int]] = []
    for g, h in products:
        ca, cb = z.encode(g), z.encode(h)
        codes.append((ca, cb))
        exact += Fraction(z.decode(ca)) * Fraction(z.decode(cb))

    def report(variant, value):
        rows.append({"experiment": "fma", "format": Z, "n": ACCUM_STEPS, "variant": variant,
                     "rel_error": _rel(Fraction(value) - exact, exact)})

    acc = z.encode(ACCUM_LEAD)
    for ca, cb in codes:
        acc = z.add(z.mul(ca, cb), acc)
    report("add(mul(g,h),acc) per step", z.to_float(acc))

    acc = z.encode(ACCUM_LEAD)
    for ca, cb in codes:
        acc = z.fma(ca, cb, acc)
    report("fma(g,h,acc) per step", z.to_float(acc))

    head = [z.encode(ACCUM_LEAD)] + [z.mul(ca, cb) for ca, cb in codes]
    report("one rounding at the end", z.to_float(z.sum(head)))
    return rows


def run(out: Path) -> list[dict]:
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    rows = dot_sweep() + matmul() + softmax() + accumulate() + fma_loop()
    keys = ["experiment", "format", "n", "variant", "rel_error", "max_abs_error",
            "max_rel_error", "overflow", "nonfinite", "lost_increment"]
    with (out / "ml_ops.csv").open("w", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=keys)
        writer.writeheader()
        for row in rows:
            writer.writerow({k: row.get(k, "") for k in keys})
    return rows
