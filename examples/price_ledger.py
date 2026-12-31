"""End-to-end example: a price ledger in five formats.

Run:  python3 examples/price_ledger.py

The point is not that A21H is "better". The point is that the *bookkeeping* question -- what is
the total notional of 10,000 trades, exactly? -- has a different answer per format, and the
exact answer is computable.
"""
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1]))

import modules  # noqa: F401  (registers the formats)
from benchmarks import datasets
from core import get
from modules.compute import ExactSum

N = 10_000


def main() -> None:
    quantities = [1 + (i % 7) for i in range(N)]
    prices = (datasets.market_cents(N) * 2)[:N]

    exact_total = sum((p * q for p, q in zip(prices, quantities)), start=0)
    print(f"{N} trades, exact notional = {float(exact_total):.10f}")
    print()
    print(f"{'format':<10}{'notional (decoded sum)':>26}{'error vs exact':>18}{'rel':>12}")
    print("-" * 66)

    for name in ("a21h14", "p24", "q1616", "z4", "z128"):
        fmt = get(name)
        acc = ExactSum()
        ok = 0
        for p, q in zip(prices, quantities):
            try:
                code = fmt.encode(p)
            except Exception:
                continue
            value = fmt.decode(code)
            if isinstance(value, str):
                continue
            acc.add_fraction(value * q)
            ok += 1
        total = acc.value
        err = abs(total - exact_total)
        print(f"{name:<10}{float(total):>26.10f}{float(err):>18.3e}{float(err / exact_total):>12.3e}")

    # float64 reference for contrast: the same sum in binary floating point
    f_total = sum(float(p) * q for p, q in zip(prices, quantities))
    f_err = abs(f_total - float(exact_total))
    print(f"{'float64':<10}{f_total:>26.10f}{f_err:>18.3e}{f_err / float(exact_total):>12.3e}")

    print()
    print("The two Z members differ in where their zone ends: z4 is fixed point on [1,4) and")
    print("float-like above it, z128 is fixed point on [1,128). A book of four-figure notionals")
    print("spends most of its values above 4, which is why z128 lands near a21h14 and z4 does not.")
    print()
    a21h = get("a21h14")
    print("A21H keeps the cent exact and the tail separately:")
    for text in ("1.00", "1.01", "127.99", "1.0000001"):
        code = a21h.encode(text)
        print(f"  {text:<10} -> 0x{code:08X} -> {a21h.decode(code)}")


if __name__ == "__main__":
    main()
