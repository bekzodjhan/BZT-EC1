# Datasets

No data files are stored in this repository. Every input set used by the benchmarks is
**generated deterministically** from a seed, so a re-run reproduces the exact numbers.

| set | generator | seed | purpose |
|---|---|---|---|
| `uniform_pm1` | `benchmarks.datasets.uniform_pm1` | 20261229 | the regime where A21H is *worse* than binary32 |
| `uniform_pm128` | `uniform_pm128` | 20261230 | the zone where the adaptive grid pays off |
| `near_integer` | `near_integer` | 20261231 | prices that sit just off a round number |
| `market_cents` | `market_cents` | 20261232 | order-book shape: cents plus a small tail |
| `loguniform` | `loguniform` | 20261233 | tiny, normal and large magnitudes in one set |
| `boundary` | `BOUNDARY` (literal list) | - | `+-0`, `+-1`, `2^7`, `2^-45`, `2^38`, `1/3`, `1/7`, ... |

When a real dataset is added: record its source, version, licence and checksum here, and do
not commit the data unless redistribution is permitted.
