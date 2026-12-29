"""Deterministic input sets. Every generator is seeded, so a re-run reproduces the numbers.

The manifest of what each set is for lives in `datasets/README.md`.
"""
from __future__ import annotations

import random
from fractions import Fraction

SEED = 20261229


def uniform_pm1(n: int = 400, seed: int = SEED) -> list[Fraction]:
    """Uniform in [-1, 1], 7 decimals — the regime where A21 is *worse* than binary32."""
    rng = random.Random(seed)
    return [Fraction(rng.randrange(-10**7, 10**7), 10**7) for _ in range(n)]


def uniform_pm128(n: int = 400, seed: int = SEED + 1) -> list[Fraction]:
    """Uniform in [-128, 128], 6 decimals — the zone where the adaptive grid pays off."""
    rng = random.Random(seed)
    return [Fraction(rng.randrange(-128 * 10**6, 128 * 10**6), 10**6) for _ in range(n)]


def near_integer(n: int = 400, seed: int = SEED + 2) -> list[Fraction]:
    """n + u with |u| in [1e-12, 1e-3) — prices that sit just off a round number."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        whole = rng.randrange(1, 128)
        scale = rng.choice((10, 100, 1000, 10**4, 10**5, 10**6, 10**7, 10**8, 10**9, 10**10))
        tail = rng.randrange(1, 3 * scale) / scale / 1000
        out.append(Fraction(whole) + Fraction(tail).limit_denominator(10**12))
    return out


def market_cents(n: int = 400, seed: int = SEED + 3) -> list[Fraction]:
    """Cents plus a small tail, the shape of a crypto order book (1.00 .. 127.99)."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        whole = rng.randrange(1, 128)
        cents = rng.randrange(0, 100)
        tail = rng.randrange(0, 10**6) / 10**8
        out.append(Fraction(whole * 100 + cents, 100) + Fraction(tail).limit_denominator(10**8))
    return out


def loguniform(n: int = 400, seed: int = SEED + 4) -> list[Fraction]:
    """Sign * 10**U(-8, 2): tiny, normal and large magnitudes in one set."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        exp = rng.uniform(-8, 2)
        val = Fraction(rng.randrange(1, 10**7), 10**7) * Fraction(10) ** int(exp)
        out.append(-val if rng.random() < 0.5 else val)
    return out


BOUNDARY = [Fraction(t) for t in (
    "0", "1", "-1", "2", "127", "128", "129", "0.5", "0.25", "0.999999", "1.000001",
    "1.0000001", "-0.999999", "0.1", "0.01", "1/3", "1/7", "65535.9999847412109375",
    "32767.9999847412109375", "-32767.9999847412109375", "1e-3", "1e-6", "1e-9",
    "1e-12", "1e-40", "1e-45", "1e38", "3.4028234663852886e38", "1e39",
)]


def all_sets(n: int = 400) -> list[tuple[str, list[Fraction]]]:
    return [
        ("uniform_pm1", uniform_pm1(n)),
        ("uniform_pm128", uniform_pm128(n)),
        ("near_integer", near_integer(n)),
        ("market_cents", market_cents(n)),
        ("loguniform", loguniform(n)),
        ("boundary", BOUNDARY),
    ]
