"""Deterministic input sets. Every generator is seeded, so a re-run reproduces the numbers.

Three groups, kept apart on purpose (see `docs/BENCHMARK_PROTOCOL.md`):

* `synthetic_*`  -- controlled distributions: uniform, normal, log-normal, heavy tail.
* `domain_*`     -- domain-shaped series (telemetry, simulation field, AI activations).
  These are **generated**, not measured real-world data. The distinction is recorded in
  `datasets/MANIFEST.md`; no real dataset is bundled because its licence has not been reviewed.
* `boundary`/`adversarial` -- values chosen to break a quantizer, not to look representative.
"""
from __future__ import annotations

import hashlib
import json
import math
import random
from fractions import Fraction

SEED = 20261229


def _fraction(value: float, places: int = 7) -> Fraction:
    """Round a float to `places` decimals and return the exact decimal, not the binary value."""
    return Fraction(round(value, places)).limit_denominator(10 ** (places + 2))


# ---- synthetic -----------------------------------------------------------
def uniform_pm1(n: int = 400, seed: int = SEED) -> list[Fraction]:
    rng = random.Random(seed)
    return [Fraction(rng.randrange(-10**7, 10**7), 10**7) for _ in range(n)]


def uniform_pm128(n: int = 400, seed: int = SEED + 1) -> list[Fraction]:
    rng = random.Random(seed)
    return [Fraction(rng.randrange(-128 * 10**6, 128 * 10**6), 10**6) for _ in range(n)]


def normal(n: int = 400, seed: int = SEED + 5, mu: float = 0.0, sigma: float = 1.0) -> list[Fraction]:
    rng = random.Random(seed)
    return [_fraction(rng.gauss(mu, sigma), 9) for _ in range(n)]


def log_normal(n: int = 400, seed: int = SEED + 6) -> list[Fraction]:
    rng = random.Random(seed)
    return [_fraction(math.exp(rng.gauss(0.0, 1.0)), 9) for _ in range(n)]


def heavy_tail(n: int = 400, seed: int = SEED + 7, alpha: float = 1.5) -> list[Fraction]:
    """Pareto(alpha) tail, sign-randomised: outliers that break a fixed-point format."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        u = rng.random() or 1e-12
        v = (1.0 - u) ** (-1.0 / alpha)
        out.append(_fraction(-v if rng.random() < 0.5 else v, 9))
    return out


def near_integer(n: int = 400, seed: int = SEED + 2) -> list[Fraction]:
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        whole = rng.randrange(1, 128)
        scale = rng.choice((10, 100, 1000, 10**4, 10**5, 10**6, 10**7, 10**8, 10**9, 10**10))
        tail = rng.randrange(1, 3 * scale) / scale / 1000
        out.append(Fraction(whole) + Fraction(tail).limit_denominator(10**12))
    return out


def market_cents(n: int = 400, seed: int = SEED + 3) -> list[Fraction]:
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        whole = rng.randrange(1, 128)
        cents = rng.randrange(0, 100)
        tail = rng.randrange(0, 10**6) / 10**8
        out.append(Fraction(whole * 100 + cents, 100) + Fraction(tail).limit_denominator(10**8))
    return out


def loguniform(n: int = 400, seed: int = SEED + 4) -> list[Fraction]:
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        exp = rng.uniform(-8, 2)
        val = Fraction(rng.randrange(1, 10**7), 10**7) * Fraction(10) ** int(exp)
        out.append(-val if rng.random() < 0.5 else val)
    return out


# ---- domain-shaped (generated, not measured real data) -------------------
def telemetry(n: int = 600, seed: int = SEED + 8) -> list[Fraction]:
    """AR(1) sensor channel with spikes and a slow drift: the shape Gorilla/SZ target."""
    rng = random.Random(seed)
    out, level = [], 20.0
    for i in range(n):
        level = 0.95 * level + 0.05 * 22.0 + rng.gauss(0, 0.05)
        value = level + (8.0 if i % 97 == 0 else 0.0)
        out.append(_fraction(value, 6))
    return out


def simulation(n: int = 576, seed: int = SEED + 9) -> list[Fraction]:
    """A 24x24 heat-diffusion field (100 Jacobi steps): smooth, low dynamic range."""
    rng = random.Random(seed)
    grid = [[0.0] * 24 for _ in range(24)]
    for i in range(24):
        grid[i][0] = grid[i][23] = 100.0
        grid[0][i] = grid[23][i] = 0.0
    for _ in range(100):
        new = [row[:] for row in grid]
        for i in range(1, 23):
            for j in range(1, 23):
                new[i][j] = 0.25 * (grid[i - 1][j] + grid[i + 1][j] + grid[i][j - 1] + grid[i][j + 1])
        grid = new
    flat = [grid[i][j] + rng.gauss(0, 1e-6) for i in range(24) for j in range(24)]
    return [_fraction(v, 6) for v in flat]


def activations(n: int = 600, seed: int = SEED + 10) -> list[Fraction]:
    """Post-ReLU activation magnitudes: a spike at zero plus a half-normal body."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        v = rng.gauss(0.0, 1.0)
        out.append(Fraction(0) if v < 0 else _fraction(abs(v) * 0.5, 9))
    return out


# ---- boundary / adversarial ---------------------------------------------
BOUNDARY = [Fraction(t) for t in (
    "0", "1", "-1", "2", "127", "128", "129", "0.5", "0.25", "0.999999", "1.000001",
    "1.0000001", "-0.999999", "0.1", "0.01", "1/3", "1/7", "65535.9999847412109375",
    "32767.9999847412109375", "-32767.9999847412109375", "1e-3", "1e-6", "1e-9",
    "1e-12", "1e-40", "1e-45", "1e38", "3.4028234663852886e38", "1e39",
)]


def adversarial(n: int = 200, seed: int = SEED + 11) -> list[Fraction]:
    """Midpoints between adjacent in-zone codes: the worst case for any nearest-even encoder."""
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        whole = rng.randrange(1, 127)
        k = rng.randrange(1, 1 << 22)
        out.append(Fraction(whole) + Fraction(2 * k + 1, 1 << 23))
    return out


def all_sets(n: int = 400) -> list[tuple[str, list[Fraction]]]:
    return [
        ("synthetic_uniform_pm1", uniform_pm1(n)),
        ("synthetic_uniform_pm128", uniform_pm128(n)),
        ("synthetic_normal", normal(n)),
        ("synthetic_log_normal", log_normal(n)),
        ("synthetic_heavy_tail", heavy_tail(n)),
        ("near_integer", near_integer(n)),
        ("market_cents", market_cents(n)),
        ("loguniform", loguniform(n)),
        ("domain_telemetry", telemetry()),
        ("domain_simulation", simulation()),
        ("domain_activations", activations()),
        ("boundary", BOUNDARY),
        ("adversarial", adversarial()),
    ]


def checksum(values: list[Fraction]) -> str:
    """Stable content hash of a dataset, so an experiment record can pin its inputs."""
    payload = json.dumps([str(v) for v in values], separators=(",", ":")).encode()
    return "sha256:" + hashlib.sha256(payload).hexdigest()
