# Experiment protocol

The rules below are the ones the numbers in `docs/RESULTS.md` were produced under. Anything not
listed here was not done, and is listed as a gap at the end.

## Inputs

* Six deterministic sets (`benchmarks/datasets.py`), seeded, no data files committed.
* Each set is fed to every format unchanged: same values, same order, same count.
* The reference is an exact `Fraction`, never a float.

## Formats and baselines

| format | role | tuning budget |
|---|---|---|
| `a21h14` | the format under test | none (one parameter set) |
| `a21h14_n9` | variant | none (registered, not benchmarked) |
| `p24` | IEEE binary32, exact implementation | none |
| `q1616` | fixed point | none |
| `posit32` es=2 | tapered precision | none (standard configuration) |

No baseline was given extra tuning, and none was handicapped: each uses its standard
configuration, the same inputs and the same implementation language (pure Python).

## Metrics

* **Accuracy**: absolute and relative error per value (exact), reported as max, mean, median,
  p90, p99, p99.9. Domain refusals (`EncodeError`) and specials (`+-inf`, NaN) are counted, not
  silently dropped.
* **Speed**: median and IQR of 5 independent runs, ns per value. No outlier removal, no
  discarded warm-up.
* **Storage**: 32 bits per value for every format; no format in this comparison wins on size,
  so size is not a differentiator and is not tabulated as a win.

## Environment

Captured automatically in `results/environment.txt` by every run:

```
cpu: AMD EPYC 9B14
cores: 4
os: Linux 6.8.0-1055-gke
arch: x86_64
python: 3.13.15 (CPython)
gcc: gcc (Debian 14.2.0-19) 14.2.0
timer: time.perf_counter
repeats: 5
```

## Reproduce

```bash
./scripts/reproduce.sh
```

That runs the tests, the self-test, both benchmark suites and the report builder. Every number
in `docs/RESULTS.md` is regenerated into `results/`.

## Gaps against a full protocol

| requirement | status |
|---|---|
| >= 5 independent repeats, median + IQR | **done** |
| environment recorded with every run | **done** |
| seeded, committed generator for every dataset | **done** |
| same inputs for every format | **done** |
| baseline versions pinned | **done** (implementations live in this repository) |
| cross-machine / cross-compiler comparison | **not done** |
| variance across processes (cold vs warm) | **not done** |
| real-world dataset (order book, sensor, text) | **not done** |
| GPU / SIMD comparison | **not done** (no kernel in this repository) |
| fp16 / bfloat16 / tf32 baselines for the ML question | **not done** |
| tuning budget for baselines documented in advance | **done**: zero for all |
