# Architecture decisions

## ADR-1 — port the verified engine instead of rewriting it

**Context** BZT-CE32 v1.4 already has a numeric core covered by a full 2^32 sweep and a C/Python
parity test. Rewriting it for a new repository would discard that evidence.

**Decision** copy `reference.py`, `a21.py`, `v14.py`, `posit.py` into
`modules/numeric/engine/` unchanged (only a package `__init__` added), and wrap them in
adapters. Provenance is recorded in the engine docstring and in `README.md`.

**Consequence** the adapters must be tested against the engine (they are:
`tests/test_engine_parity.py`, 12,000 comparisons). The engine keeps its own style, which
differs from the core's; that is accepted.

## ADR-2 — `decode` returns `Fraction` or a special string, never a float

**Context** floats cannot represent `1 + 2^-32`; returning one would silently destroy the
property the format exists for.

**Decision** finite values decode to `Fraction`; `"inf"`, `"-inf"`, `"nan"` are strings.

**Consequence** callers who want a float call `to_float` explicitly and know what they lose.
The CLI prints both the float and the exact fraction.

## ADR-3 — declare unavailable modules instead of omitting them

**Context** The ecosystem names compression and AI as planned modules. An absent module that
nothing mentions looks like an oversight; a stub that returns zeros would be a lie.

**Decision** `declare_unavailable(name, module, reason)` puts the gap in the registry with the
acceptance condition written down.

**Consequence** `list-modules` and `self-test` print `SKIP — <reason>`; `get()` raises
`ModuleUnavailable` with that reason.

## ADR-4 — exact arithmetic goes through `dyadic`, not through a fixed grid

**Context** The inherited code assumed a `2^-23` grid, which is false for hull codes (`g >= 6`
reaches `2^-49`). That assumption produced a silent wrong answer (F-A16).

**Decision** every exact operation asks the format for `dyadic(code) = (sign, p, k)` and
accumulates integer bins per exponent.

**Consequence** exactness holds for every finite code of every dyadic format, and the bug
cannot come back without failing `tests/test_regression_fa16.py`.

## ADR-5 — the core does not depend on numpy

**Context** BZT-CE32's `import bzt_ce32` failed without numpy because of one module-level
import, which is a real deployment problem (and was observed twice in this project).

**Decision** `core/`, `modules/` and `tests/` use the standard library only. numpy is an
optional extra (`.[dev]`) for future vectorised work.

**Consequence** `python3 -c "import core"` works on a bare image; the CI job installs only
pytest.

## ADR-6 — every benchmark writes CSV, and the report is regenerated, never edited

**Context** Numbers drift when prose is edited by hand.

**Decision** `bzt-ec1 benchmark` writes `results/*.csv`; `bzt-ec1 reproduce-report` rebuilds
`results/REPORT.md` from a fresh run. `docs/RESULTS.md` quotes those CSVs and states the
environment.

**Consequence** a stale claim is visible: re-running the report changes the numbers, and any
disagreement between prose and CSV is a bug in the prose.

## ADR-7 — only ACCEPT formats are benchmarked

**Context** `a21h14_n9` exists and is tested, but adding it to every table multiplies the work
without answering a question.

**Decision** `benchmarks/*.py` lists four formats; `a21h14_n9` is registered and tested but not
benchmarked until the geometry question (P7) is asked.

**Consequence** the experimental status is honest and the tables stay readable.

## ADR-8 — document the `n = 0` redundancy instead of "fixing" it

**Context** 0.4 % of codes decode to values that BODY represents at least as well, so
`encode(decode(c)) != c` for them.

**Decision** keep the behaviour (it is the better encoding for `|x| < 1`), pin it with a test,
and recommend dropping those codes in the next format version rather than changing the value
set inside a patch release.

**Consequence** the invariant is stated precisely ("exact except for redundant `n = 0` ring
codes, where the value moves by at most one BODY ulp") instead of being claimed and broken.

## ADR-9 — the selector measures, it does not consult a table

**Context** A hardcoded "A21H is good for prices" rule would be a claim without evidence, and it
would go stale the moment the encoder changes.

**Decision** `selector.choose()` encodes the workload (or a 1,000-value sample) with every
candidate, computes exact error and measured encode time, then applies the caller's requirements.
The decision carries those numbers.

**Consequence** the selector is slower than a lookup table (milliseconds), and its answer depends
on the machine. Both are visible in the output, which is the point.

## ADR-10 — the fallback is binary32, and it is loud

**Context** When no candidate meets a requirement, something must be returned.

**Decision** return `p24` (the best-understood format here) with `fallback=True`, the violated
constraints and the measured numbers that caused each rejection. Never raise, never silently
downgrade.

**Consequence** a caller can branch on `fallback` and still get a usable format plus an audit
trail.

## ADR-11 — the native path is a second implementation, not a replacement

**Context** The C encoder is 4,000x faster than the Python one, but the Python one is the
specification.

**Decision** keep Python as the source of truth; load C through ctypes; require a 40,000-case
bit-parity test before any native number is reported; `self-test` reports the parity and refuses a
pass without it.

**Consequence** two implementations must be maintained. The parity test makes that a feature
(it found no bugs, which is itself evidence).

## ADR-12 — experiment records are written by the code, not by hand

**Context** Hand-written experiment logs drift from reality.

**Decision** `benchmarks` suites call `experiments.record()` themselves; the record includes the
commit, the dirty paths, the environment and the metrics. `record()` refuses to overwrite an id.

**Consequence** re-running a benchmark adds a record rather than editing one, so the history of a
number is visible. Artifact paths (`results/`, `experiments/records/`) do not count as "dirty",
because regenerating them is what a run does.

## ADR-13 — quantizers are fitted, and the asymmetry is stated

**Context** Comparing an unfitted format against unfitted int8 would be unfair in the other
direction: int8 without a scale is meaningless.

**Decision** fit every quantizer on the dataset it is measured on, and print `fitted=True` in the
CSV. State the asymmetry in every document that shows the table.

**Consequence** the comparison measures "no calibration needed" as a property of A21H, and the
per-bit conclusion (A21H loses) is honest.
