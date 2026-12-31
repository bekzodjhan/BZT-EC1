# Changelog

All notable changes. Versions follow the format `semantic_version` in `spec/a21h14.json` for the
format and an ordinary package version for the code.

## 0.21.0 - 2026-12-31

Phase 0 of the master specification: the baseline audit of the three named repositories. This
release adds no numeric code; it adds the evidence that says which code to trust.

### What was added

- `docs/baseline/BASELINE_AUDIT.md` — scope, environment, ranked findings, per-repo state, and the
  structural recommendation. It reports the fact that changes the plan: **this repository is the
  port of `BZT-CE32-bit21-bit24` v1.4.0**, so "three repositories" are two code bases plus two
  research programmes.
- `docs/baseline/REPOSITORY_INVENTORY.csv` — branches, tags, file counts, licence, CI shape and
  measured test totals per repository.
- `docs/baseline/CLAIMS_REGISTER.md` — every audited claim with an id, a class (THEOREM / EMPIRICAL /
  HYPOTHESIS / ANALOGY) and a status (`verified-here`, `verified-upstream`, `domain-limited`,
  `withdrawn`, `unsupported`, `open`).
- `docs/baseline/CRITICAL_ISSUES.md` — P0–P2 with reproducer, impact, what closes it and owner phase.
- `docs/baseline/TEST_BASELINE.md` — the exact commands, the environment, the raw totals, and every
  delta from a repository's own documented number.
- `docs/baseline/PRIOR_ART_PLAN.md` — the eight-source search that must precede any novelty word.
- `docs/baseline/EXECUTION_BACKLOG.md` — B-01…B-28, phase-ordered, with acceptance criteria.
- `docs/adr/0001-one-source-of-truth.md` — this repository is normative for the A21H family; CE32
  becomes an artifact repository; no file is deleted; the monorepo decision waits for the spec.

### Findings that were fixed in the source repositories

- **F-A16 (`BZT-CE32-bit21-bit24`)** — exact accumulation read A21H codes at IEEE binary32 offsets:
  `dot([1.5],[1.5])` returned `1.906e-19` instead of `2.25`, silently. Fixed there (format is now
  mandatory; a bare code raises `TypeError`), regression tests replace the two `xfail`s.
- **F-A15 (`BZT-CE32-bit21-bit24`)** — CI built `selftest_v14` and never ran it, and the pytest
  parity test used `PATH`'s `python3` (measured: it *failed* in a clean venv, not skipped). Fixed;
  the C job now runs the 263,886-vector parity check.
- **M6 / P0-3 (`Bekzodjon-Teoriyasi`)** — the ring encoder leaked `ValueError`/`OverflowError` for
  NaN/∞, and CI *printed* its own FAIL ids with a `python3 -c` one-liner that always exits 0.
  Fixed: typed `CodecError`, `mathcheck` exits 1 on FAIL, CI gates on `run_all`.
- **P1-2 (`Bekzodjon-BZT-X-QDI`)** — the 5.25-bit claim was withdrawn at `README.md:39` and still
  sold at `README.md:59`. Stripped in place with claim ids, plus `CLAIMS.md` and a
  `scripts/check_retired_claims.py` gate in CI.

### Measured baselines (this audit, fresh venvs)

| repository | command | result |
|---|---|---|
| `Bekzodjon-Teoriyasi` | `pytest glyph bztp/tests bztx/tests bench codecs -q` | 160 passed; `run_all --quick` all rc=0 **with `M6 FAIL` inside** |
| `Bekzodjon-BZT-X-QDI` | `pytest experiments -q` | 312 passed, 12 skipped; `proofs/round_bound.py` → `PROOF OK` |
| `BZT-CE32-bit21-bit24` | `pytest tests -q` | **366 passed, 1 failed**, 2 xfailed (documented: "367 passed") |
| this repository | `pytest tests -q` | 507 passed, 1 skipped (`zfpy` absent) |

### What this release does not do

No benchmark number was verified: every CSV in `results/` stays unverified until Phase 5
regenerates it in a pinned environment (B-19, B-20). No prior-art search was performed, so no
novelty claim is made or implied.

## 0.20.0 - 2026-12-31

The last open item on the audit list was that **fused multiply-add was undefined**: the spec said
nothing about it, and `dot` rounding once over the whole sum made it easy to assume fma was either
unnecessary or a drop-in improvement. Both assumptions are now measured, and the answer is
"define it, but do not sell it as accumulation".

### What was added

- `ZFormat.fma(a, b, c)` — exact product, exact add, one round: **≤ 0.5 ulp**. Special cases follow
  the arithmetic table (`inf·0` → NaN even with a finite `c`, opposite infinities → NaN), and a zero
  result takes `sign(a·b) & sign(c)`, so `fma(-0, 1, -0) = -0`.
- `z_fma` in `csrc/zarith.c`, bit-identical to the Python version (600 random triples per member
  plus the full 6³ special matrix per member).
- `tests/test_fma.py`, 24 tests: the 0.5-ulp bound on 2,000 triples per member, the specials, the
  C parity, and two comparison tests that carry the numbers below.
- A `fma` experiment in `bzt-ec1 benchmark --suite ml-ops`.

### What the measurement says (2,000 steps onto a lead value, all four members)

| path | relative error |
|---|---|
| `add(mul(g, h), acc)` per step | 9.92e-04 |
| `fma(g, h, acc)` per step | 9.92e-04 — **identical to the last bit** |
| `sum` of the products, one rounding at the end | 1.56e-05 — **63× closer** |

fma removes the *product* rounding. In a long sum the error is the *accumulator* rounding, which fma
still performs. So the honest conclusion is the opposite of the tempting one: fma is not the
accumulation path, `sum`/`dot` is, and the spec now says so instead of leaving a gap.

Where fma does pay is scalar cancellation: with `c ≈ -a·b`, mul-then-add is worse on 1,999–2,000 of
2,000 triples (never better), which is exactly the case where two roundings compound.

### Also

- `docs/FORMAT_SPEC.md` gained the normative `fma` subsection (bound, specials, zero-sign rule, and
  the measurement that rules it out as an accumulation strategy).
- `docs/KNOWN_LIMITATIONS.md` item 28 now states the measured conclusion instead of "undefined".
- The `accumulate` experiment also reports `per-step fma` with a multiplier of 1: the same total as
  per-step rounding, which is the same finding from the other direction (no product to round).

## 0.19.0 - 2026-12-31

The audit list had one item left that mattered: **the arithmetic existed only in Python.** Every
error bound in `docs/FORMAT_SPEC.md` (add/sub/mul/div, `dot`, `sum`) was backed by a `Fraction`
reference and by nothing else, so "the format is fast" and "the format is exact" were claims about
two different artifacts. This closes that gap and reports what the port found.

### What was added

| file | what it is |
|---|---|
| `csrc/zarith.c` + `.h` | `add`, `sub`, `mul`, `div`, `sum`, `dot`, `dot_naive` on exact dyadics with 768-bit bignums; a fixed-point accumulator at `2^-294`; round-half-even identical to the encoder |
| `csrc/bench_zarith.c` | encode, decode, the four scalar ops, exact dot, per-step dot, plus float32 and float64 dot over the same vector |
| `benchmarks/c_arith.py` | `bzt-ec1 benchmark --suite c-arith` → `results/c_arith.csv`, with the machine, compiler and Python version in every row |
| `tests/test_c_zarith.py` | parity with the Python reference: 19,200 random pairs per member/op, the special matrix, the non-canonical corners, an exponent sweep, and `sum`/`dot` at seven lengths |

### What it cost, measured (`results/c_arith.csv`, z128, 65,536 elements)

| op | C | Python reference | ratio |
|---|---|---|---|
| add | 47 ns | 17.6 µs | 370× |
| mul | 13 ns | 17.8 µs | 1300× |
| div | 29 ns | 18.8 µs | 640× |
| dot (exact) | 13.2 ns/element | 11.5 µs/element | 870× |
| dot (per-step rounding) | 72 ns/element | — | exact is 5.5× faster |
| dot, float32, same vector | 0.87 ns/element | — | exact is 15× slower |

The Python column measures an interpreter plus `Fraction`; it is not a claim about the format. The
last two rows are the honest trade: exact accumulation costs 15× against a vectorised float32 dot,
and buys the error staying at the final rounding instead of growing with the length (`ml-ops`,
C74–C77).

### Bugs the port found

Five, all before the branch was pushed, all now covered by a reproducing case in
`reports/audit/ISSUE_REGISTER.md` (AUD-011 … AUD-016). The one worth naming: the accumulator
returned the positive half of the sum and never subtracted the negative half (AUD-014). It passed
19,200 random pairs per member/op and failed only on a five-term dot whose terms were ~2^150 and
whose result was ~2^10 — cancellation, the exact case the feature exists for. Uniform random
operands are not a test of an exact accumulator; that is now a rule in this repository.

### Also

- `docs/FORMAT_SPEC.md` gained an implementation-note subsection: exact split, one rounding, sticky
  bit for division, fixed-point accumulation, and how reserved codes are read.
- `docs/KNOWN_LIMITATIONS.md` items 27–28: the C arithmetic is a *re-implementation*, not an
  independent one (a shared misreading would look like agreement), and FMA remains undefined.
- `csrc/libbzt.so` is no longer tracked. It was committed before `.gitignore` listed it, so the
  repository carried a stale binary next to the sources; CI builds it in both jobs, and a missing
  library already fails loudly under `BZT_REQUIRE_NATIVE=1`.
- `src` untouched; the Python reference stays the definition.

## 0.18.0 - 2026-12-31

The brief's rule — never delete an older generation, keep each one separately — was the last
unchecked item on the audit list. `archive/` was empty; it is not any more.

### What was added

| directory | source | commit | size |
|---|---|---|---|
| `archive/theory/bztp` | `bekzodjhan/Bekzodjon-Teoriyasi` | `33be259` | 6 modules (11 files) |
| `archive/theory/bztx` | `bekzodjhan/Bekzodjon-Teoriyasi` | `33be259` | 30 modules (60 files, 27 result JSONs) |
| `archive/qdi/bztqdi` | `bekzodjhan/Bekzodjon-BZT-X-QDI` | `dcba259` | 13 modules + 3 reports |

`archive/README.md` records provenance, what each generation actually claimed (in its own words,
including the limits its own docstrings admit), and where the A21H / CE32 line lives — that line
never left this repository, so it is preserved in place and the map points at the files.

### Why compile-only

The archived code is not inert: `bztx/realdat.py`, `omni_long.py` and `orbital.py` download from
NASA SPDF, JPL Horizons and SatNOGS; `bztx/native.py` and `run_all.py` shell out to a compiler and
a module runner; `bztqdi/*` imports numpy at module level. `tests/test_archive.py` therefore runs
`py_compile` over all 49 files — proof they are intact Python — and asserts nothing in `modules/`
imports the archive. Executing it would mean network calls and subprocesses in the test suite for
no benefit.

### What the reading changed

* `BZT-R32` is the direct ancestor of the Z zone: hull side bit + binary32 of `d = min(x, 1-x)`,
  domain `[0, 1]`, and bit-identical to binary32 below 0.5. Its docstring says so; the archive now
  says it in one place instead of leaving it to be rediscovered.
* `bzt_float.py`'s lossy mode is a *residual* codec with a per-block bound `(hi-lo)·2^-25`, not a
  32-bit value format. Nothing in this repository supersedes it or is superseded by it: different
  object.
* `BZTD_ARITHMETIC.md` already had the distance-only KL identity and the one-log logit; that is a
  separate line from the number formats and is kept as a report, not promoted to a claim here.

## 0.17.0 - 2026-12-31

The brief asks whether BZT helps a model's inner loops. This release answers with measurements of
the four operations a network is made of, against an exact rational reference, and with no
heavier dependency than `struct` for the binary32 control.

`bzt-ec1 benchmark --suite ml-ops` writes `results/ml_ops.csv` (36 rows, ~2 s).

### Dot product, length 16 .. 4096

| n | z128, exact accumulation | z128, per-step rounding | p24 sequential f32 | fp16 sequential |
|---|---|---|---|---|
| 64 | 1.4e-10 | 1.1e-08 | 1.4e-07 | 1.2e-03 |
| 256 | 9.7e-09 | 5.5e-08 | 7.6e-07 | 2.3e-03 |
| 1024 | 5.6e-10 | — | 2.9e-08 | 4.7e-04 |
| 4096 | 1.6e-09 | — | 2.7e-07 | 3.2e-04 |

The exact column is the final rounding of the exact sum (z128's grid is 2^-22 relative, so it
cannot do better and does not do worse). The per-step column is the same format with a rounding
after every product and every partial sum — 5x worse at n = 256. fp16 is three to four orders of
magnitude away from either.

### Matmul 32x32

`max_abs_error` against the exact rational product: z128 1.09e-07, float64 1.01e-07, p24
(sequential f32) 1.01e-07. Relative error is where they separate: 2.25e-07 for z128 against
1.7e-04 for float64 and 1.1e-04 for p24 — the cancellation cases that a relative metric exposes.
At 32 terms the absolute error is dominated by the format's grid (2^-23 of ~1), which is why the
absolute column looks equal: this size cannot separate them, and the report says so.

### Softmax: the max-subtraction is about overflow, not accuracy

At logit scale 1 and 10 the stable and unstable forms give the *same* answer (max |error| 6.7e-09
and 1.4e-08), because z128's exact sum removes the accuracy argument for subtracting the max. At
scale 100 the unsubtracted form produces 12 non-finite outputs (`exp(v)` overflows to `inf`, then
`0 / inf` and `inf / inf`) while the subtracted form stays at 8.8e-08. So: keep the max
subtraction; it is not optional.

### Accumulation: 10,000 increments of 1e-3 onto 1e3

| form | error vs total | share of the increment lost |
|---|---|---|
| float64 sequential | 1.7e-15 | 1.1e-10 |
| p24 sequential f32 | 1.2e-06 | **7.5%** |
| z128 per-step | 6.9e-07 | 4.4% |
| z128 exact | 4.5e-08 | **0.29%** |

This is the column that matters and the one a total-relative-error report hides: float32 loses a
fourteenth of every small gradient added to a large running sum, exact accumulation loses 0.3%,
which is the final rounding and nothing else.

### Also

* `speed.py` and `quant.py` now carry the same four Z members as `accuracy.py`; a reader no longer
  has to guess which members are "supported".
* `examples/price_ledger.py` runs the book through `z4` and `z128` as well: on four-figure
  notionals z128 lands next to a21h14 (6.45e-05 against 7.00e-05 absolute notional error) while
  z4 trails (9.62e-04), which is exactly the zone-width trade the family exists to expose.

## 0.16.0 - 2026-12-31

The Z family reaches the product path: the selector can see it, it has arithmetic, and it is
verified over all 2^32 codes.

### The selector was blind to the Z family (AUD-009, AUD-010)

`selector/policy.py` shipped four candidates — `a21h14`, `p24`, `q1616`, `posit32` — so
`bzt-ec1 select --max-abs 1.2e-7 --max-rel 1.2e-7` answered a21h14 and never mentioned z128,
although z128 meets both bounds. Worse, the timing column took the native path only for a21h14:
a21h14 was timed in C (648 ns/value) and z128 through Python (6438 ns/value), an 8x artefact that
decided the ranking.

Both are fixed. The candidate set is the eight shipped formats, `--candidates` exposes it, and
`_native_encoder(fmt)` gives every format with a C implementation the same measurement path. A 10%
tie-break prefers the smaller relative error inside the timing noise floor, so a 3%-slower format
that is twice as accurate is not rejected by jitter.

The two decisions the family exists for, both pinned by tests:

| workload | requirement | chosen | measured |
|---|---|---|---|
| values in `[1,2)` | `max_abs <= 1e-8` | `z4` | 3.70e-09 (a21h14 rejects: 1.19e-07) |
| integers + 1e-9 near 100 | `max_abs <= 1e-7` | `a21h14` | 4.44e-13 (every Z member rejects) |

### Z arithmetic: exact-then-round

`add`, `sub`, `mul`, `div`, `sum`, `dot` on all four members, in `modules/numeric/zfamily.py`.
Operands are decoded to exact dyadic rationals, the operation is exact, and one rounding produces
the result — so each op is correctly rounded (`|err| <= 0.5 ulp(result)`) and `dot`/`sum` keep
that bound for any length, which a per-step loop does not (`dot_naive` is the control).
`docs/FORMAT_SPEC.md` gained a normative "Z arithmetic" section; `tests/test_z_arithmetic.py` adds
28 tests, including the IEEE special-value table and overflow/underflow.

### Every Z code verified (F-EC1-04 extended)

`csrc/exhaustive_z.c` sweeps all 2^32 codes per member and checks three invariants: code order is
value order (both halves — the sign bit mirrors it), canonical codes re-encode to themselves, and
non-canonical codes keep their value. Result, `results/exhaustive_z.csv`:

| member | codes | order violations | canonical mismatches | values lost |
|---|---|---|---|---|
| `z4` | 4,294,967,296 | 0 | 0 | 0 |
| `z16` | 4,294,967,296 | 0 | 0 | 0 |
| `z64` | 4,294,967,296 | 0 | 0 | 0 |
| `z128` | 4,294,967,296 | 0 | 0 | 0 |

The counters also confirm the specials exactly: 2 zeros (`±0`), `2 x 2^21` subnormals per member,
and `infs = inf_payload + 2` (the overflow payloads are legal, only `±1` is canonical).

### Smaller fixes

* `make -C csrc sanitize` now compiles `zfamily.c`; the fuzz driver checks the Z round trip as
  **bit exact** (every Z value is a double, so there is no tolerance) — 800k codes, 0 failures.
* `csrc/selftest_fast.c` covers the Z family: published anchors for `0, ±0, 1, 1.5, 2, 4, 128`,
  `±inf`, NaN, plus 200k increasing codes per member for order and canonicity.
* `bzt-ec1 exhaustive --z` writes `results/exhaustive_z.csv` and records the run.

## 0.15.0 - 2026-12-31

The Z family gets a C implementation, an ML verdict, and a correction to one 0.14.0 claim.

### C implementation, bit for bit (`csrc/zfamily.c`)

`z_encode` / `z_decode` / `z_is_canonical` for all four members, on exact double arithmetic: every
scaling is a power of two and the `v - 1` subtraction is exact by Sterbenz, so the C path is not
"close to" the Python path — it is the same encoder. `tests/test_c_zfamily.py`: 6,000 values and
6,000 codes per member, encode, decode, canonicity, specials, roundtrip — **17 tests, 0
mismatches**.

This closes part of AUD-005: the C side now covers `a21h14` and all four Z layouts.

### Correction: the 15x encoder win is a Python win, not an algorithmic one

0.14.0 said `z128` "delivers A21H's zone accuracy with a 15x faster encoder". Measured inside C
(`csrc/bench_z.c`, 2M values, median of 5, `results/native_z.csv`):

| format | encode ns | decode ns |
|---|---|---|
| `a21h14` | 31.5 | 16.1 |
| `z4` / `z16` / `z64` / `z128` | 33.5 | 13.9 |

So in C the encode cost is **equal** (33.5 vs 31.5 ns, Z is 6% slower) and decode is 14% faster.
The 15x gap is real only for the Python reference implementation (6.5 µs vs 98.9 µs), where A21H's
candidate search costs far more than one `floor(log2)` plus one rounding. Both statements are now
in the ledger; the README column is labelled "encode, Python".

### Theorem 4: why z128 has no near-integer ring

`proofs/limits.md` §4. In a format whose code order is the value order, every interval `[n, n+1)`
owns a contiguous block of codes, so refining near an integer multiplies *that block*. Refining by
16x over a band of `2^-4` doubles the block, which halves the zone width. A21H affords both grids
only because it puts the hull in a second class over the same range — and that is exactly what
breaks its code order (AUD-008). Pinned by `tests/test_limits.py`:
`127 * 2^22 = 532,676,608` used of `2^29`, spare `4,194,304` (`2^15` per interval, 0.8%), and
doubling the resolution needs `128 * 2^22 = 2^29` — one whole payload.

### ML verdict: no measurable effect, and the control proves the harness could see one

`results/ml_task_summary.csv`, 5 seeds, weights rounded through the format after every SGD step:

| format | test loss | accuracy | max weight deviation |
|---|---|---|---|
| float64 | 0.23818 | 0.917 | — |
| `p24` | 0.23818 | 0.917 | 4.9e-07 |
| `a21h14` | 0.23818 | 0.917 | 1.5e-06 |
| `z4` / `z64` / `z128` | 0.23818 | 0.917 | 1.4e-06 … 1.7e-06 |
| fp16 | 0.23819 | 0.917 | 1.5e-02 |
| bf16 | 0.24117 | 0.917 | 1.3e-01 |

The Z family is ML-neutral on this task, like A21H, and bf16's +1.3% loss confirms the harness has
power. **None of these formats is an ML speed or accuracy win; the 32-bit ones are simply not the
bottleneck.** That is the honest answer to the brief's §9 for this task size.

Tests: 357 passed, 1 skipped.

## 0.14.0 - 2026-12-31

"Beat posit32 and binary32 everywhere" — answered with counting, then with four new formats.

### `proofs/limits.md`: what 32 bits cannot do

Three theorems, every integer re-computed by `tests/test_limits.py`:

1. **Relative ceiling.** No 32-bit format has relative error `2^-25` over `[2^-126, 2^128)`;
   `2^-24` is the maximum and binary32 attains it using **99.2% of the code space**
   (4,261,412,864 of 4,294,967,296 codes). There is no room left to improve.
2. **Zone budget.** `(2^m - 1)·2^k + (254 - m)·2^(r-1) <= 2^31` is the exact frontier between
   zone width, zone accuracy and relative accuracy.
3. **The zone costs a bit.** Relative `2^-24` plus absolute `2^-25` on `[1,2)` needs
   2,155,872,256 codes per sign against 2,147,483,648 — **8,388,608 codes short**.

A single 32-bit format that is best on every axis does not exist. The family is not a compromise;
it is the only shape that can be best per workload.

### The Z family: four members on the zone frontier

`modules/numeric/zfamily.py` — 1 sign, 2 mode bits, 29 payload. Mode `00` = `[0,1)` (21-bit
significand), `01` = `[1, 2^m)` fixed point on a `2^-k` grid, `10` = `[2^m, 2^128)` (22-bit
significand), `11` = NaN. The modes partition the positive line, so the code order *is* the value
order over the whole space.

| member | zone | absolute error | `domain_telemetry` | encode |
|---|---|---|---|---|
| `z4` | `[1,4)` | `2^-28` = 3.7e-09 | 1.90e-06 | 8.2 µs |
| `z16` | `[1,16)` | `2^-26` = 1.5e-08 | 1.90e-06 | 8.2 µs |
| `z64` | `[1,64)` | `2^-24` = 6.0e-08 | **5.94e-08** | 8.2 µs |
| `z128` | `[1,128)` | `2^-23` = 1.2e-07 | 1.19e-07 | **6.5 µs** |

Against the incumbents, same data, exact rational reference:

| axis | best Z member | binary32 | A21H | posit32 |
|---|---|---|---|---|
| absolute error in `[1,4)` | **3.70e-09** (`z4`) | 1.18e-07 | 1.18e-07 | 7.39e-09 |
| absolute error in `[1,128)` | 1.19e-07 (`z128`) | 3.81e-06 | 1.19e-07 | 4.76e-07 |
| absolute error, telemetry data | **5.94e-08** (`z64`) | 9.53e-07 | 1.19e-07 | 1.19e-07 |
| encode, pure Python | **6.5 µs** (`z128`) | 7.4 µs | 98.9 µs | 12.4 µs |
| decode, pure Python | **2.8 µs** (`z128`) | 3.6 µs | 4.2 µs | 7.7 µs |
| code order = value order | **yes** | yes | **no** (AUD-008) | yes |
| exact `±0/±inf/NaN` | yes | yes | yes | no `±inf` |

The honest wins:

* **`z128` delivers A21H's zone accuracy with a 15x faster encoder.** Same 1.19e-07 absolute
  error on `[1,128)`, same specials, no search (one `floor(log2)` plus one rounding), and a code
  space that is monotone in value — which A21H's is not. It loses only near-integer refinement,
  where A21H's hull ring reaches 1.48e-08 and `z128`'s uniform grid stays at 1.19e-07.
* **`z4` beats posit32 in the zone by 2x and encodes 1.5x faster.**
* **`z64` halves the error of every other format on `domain_telemetry`** (5.94e-08 vs 1.19e-07),
  because that data lives in `[1,64)` — the case the family exists for.

The honest losses: `z4`/`z16`/`z64` are *worse* than A21H on data that spills outside their zone
(7.62e-06 vs 1.19e-07 on `synthetic_uniform_pm128`), because everything above `2^m` falls back to
a 22-bit relative mode. posit32 still wins relative accuracy almost everywhere. That is Theorem 3
doing its job, and it is why the selector, not a single format, is the answer.

### AUD-008: A21H's ordering claim was false

`spec/a21h14.json` said the sort key was "monotone in value over the whole code space". It is not:
the classes cover overlapping ranges, so codes are grouped by class. Canonical counterexample:
`0x1fff9c1a` = 127.9999999998 sorts below `0x200069aa` = 1.5e-40. The spec now says "WITHIN one
class only", carries the counterexamples and a class-aware comparison recipe; `docs/PAPER.md` §7
(which already said this) is now consistent with it. No decode rule changed.

### New tooling

`tools/design_space.py` measures every format on the same exact values and prints the
non-dominated set: `results/design_space.csv`.

Tests: 339 passed, 1 skipped.

## 0.13.1 - 2026-12-31

The speed table's heading read "median of 5 runs" while the data was 30. It now reads the count
from `results/speed.csv`, so the label cannot drift from the numbers again.

## 0.13.0 - 2026-12-31

Roadmap Phase 4: the Python suites now run under the same protocol as the native one.

### Protocol (`benchmarks/protocol.py`)

- **30 repetitions** instead of 5, matching `docs/BENCHMARKS.md`. `BZT_BENCH_REPEATS` overrides it
  for a quick local loop; anything quoted comes from the default.
- **one untimed warmup** before the timed loop, so the first sample is not paying for page-ins.
- the manifest now names `commit`, `dirty_paths` and the 16-hex prefix of `spec/a21h14.json`, so a
  number can be traced to the tree that produced it.
- `dirty_paths()` moved here from `benchmarks/native_protocol.py` and fixed for renames: porcelain
  v1 `-z` emits a rename's source path as its own entry with no status, which the old parser turned
  into a bogus path. `tests/test_benchmark_protocol.py` covers modified, staged, untracked, rename
  and clean cases against a throwaway repository.

### Numbers (30 repetitions, Python 3.13, this container)

| format | path | encode ns/value | decode ns/value |
|---|---|---|---|
| q1616 | python | 1,734.8 | 646.7 |
| p24 | python | 7,674.5 | 3,758.2 |
| posit32 | python | 12,842.9 | 7,517.0 |
| **a21h14** | python | **104,620.4** | **4,425.9** |
| a21h14 | native | 630.1 | 649.3 |

The Python encoder is the honest weak point: 104.6 µs per value, 14x the pure-Python binary32 path.
That is `Fraction` arithmetic over a three-grid exact search, not a property of the format — the C
core is 630 ns. Decode is unremarkable (4.4 µs, 1.2x the Python binary32 path). Comparing the
Python row to the native row is a language comparison, and `docs/BENCHMARK_PROTOCOL.md` says so.

Tests: 290 passed, 1 skipped.

## 0.12.0 - 2026-12-31

Roadmap Phase 2 / master plan P1: the encoding error bound, derived from the spec, with every
bound shown to be attained.

### `proofs/error_bound.md`

Five theorems, each proved from `spec/a21h14.json` and from the nearest-code lemma (P4):

| region | bound | attained at |
|---|---|---|
| `1 <= |x| < 128` | `e <= 2^-23` (`e/|x| <= 2^-23`) | `|x| = 1.5 + 2^-23` |
| `2^-33 <= d < 2^-32` | `e <= 2^-49` | `d = 2^-33` |
| `0 < d < 2^-33` | `e <= 2^-34 + 2^-50` | `d = 2^-34 + 2^-50` |
| `[2^-126, 1) ∪ [128, 2^128)` | `e/|x| <= 2^-22` | approached as `|x| -> 2^k+` |
| `[2^-148, 2^-126)` | `e <= 2^-148` | `|x| = 2^-148` |
| `|x| < 2^-148` | `e = |x|` | — |
| `|x| >= 2^128` | `±inf`, no finite bound | — |

### The finding

The roadmap and the master plan both assumed the format gets `2^-50` near an integer. It does not.
Accuracy improves to `2^-49` at `d = 2^-33`, and *below that it degrades again* to `2^-34`, because
the nearest code there is the exact integer (`r = 0`) and the next ring point is `2^-33` away. The
32-level clamp and the `r = 0` convention together cost a factor `2^15`.

That is a real limitation of the design, not a bug: exact integers and a finite level table are
worth more than the last five bits below `2^-33` in a format whose stated job is accuracy near
integers, and the zone's `2^-23` guarantee is unaffected. But it means "near-integer accuracy" in
the marketing sense should be quoted as `2^-34`, not `2^-49`. Both numbers are now in the ledger.

### Tests

`tests/test_error_bound.py`: each theorem's bound on a sweep, each sharpness witness as an
equality, the underflow/overflow rows, and the constants quoted in the note.

Tests: 285 passed, 1 skipped.

## 0.11.0 - 2026-12-31

Roadmap Phase 3: the C++ decoder the roadmap asks for ("Kotlin or C++"), and differential tests
across three implementations.

### What already existed

The repository already had a spec-written Python decoder (`modules/numeric/independent.py`, checked
by `tests/test_independent_decoder.py` against 20,000 random codes and the boundary set) and a
spec-only encoder check (`modules/numeric/independent_encode.py`, bisection on the exact decode,
`tests/test_independent_encoder.py`). Phase 3's remaining item was a decoder in a *different
runtime*, which is what this release adds.

### `tools/refdec/refdec.cpp` — third decoder, second language

Written from `spec/a21h14.json`, with a third implementation strategy:

- **integer only.** Every finite value is `sig * 2^exp` with `sig < 2^51` and `-148 <= exp <= 106`,
  so the decoder never uses a floating-point type. A double-based decoder cannot tell a correct
  answer from a value that merely rounds to it.
- **the geometry is recomputed** from the level index (`g = 31 - (j >> 16)`,
  `d = (2^16 + m) * 2^-(g+18)`) rather than looked up.

It prints `<sig> <exp>` per code, so the comparison against the engine is exact rational equality,
not a tolerance.

### Differential tests (`tests/test_refdec_cpp.py`)

| test | codes | mismatches |
|---|---|---|
| golden vectors from `spec/golden_vectors.csv` | 16 | 0 |
| structured sweep: every class, both grids, both sides, level boundaries | 146 | 0 |
| the first 65,536 codes (a whole level-31 half-cell) | 65,536 | 0 |
| random codes, fixed seed | 50,000 | 0 |
| one code per hull level and side | 1,024 | 0 |
| every sampled code decodes (no crash, no skip) | 5,000 | 0 |

The test builds the binary into `tools/refdec/refdec` (gitignored) with `-Wall -Wextra -Werror`,
and skips if `g++` is absent; CI has it.

### A correction worth recording

The first draft of this release overwrote `tests/test_independent_decoder.py` instead of adding a
new module, and claimed the repository had no independent decoder. It had one. The file was
restored from git and the new tests live in their own module; the claim in this entry is the
corrected one. Test collection went 272 -> 278, not 266.

Tests: 278 passed, 1 skipped.

## 0.10.0 - 2026-12-31

Execution roadmap Phase 0 (audit) and Phase 1 (single source of truth). No format behaviour
changed: the encoder, the decoder and every published number are the same as 0.9.6.

### Phase 0 — audit, no code changes

- `tools/layout_inventory.py` extracts the layout from the Python engine, from the C `afmt`
  initialisers and from the bit tables in `docs/FORMAT_SPEC.md`, and compares the fields that are
  comparable. It exits non-zero on any disagreement, so the three copies can no longer drift
  silently — the failure mode behind F-S8 and F-S9.
- `reports/audit/LAYOUT_INVENTORY.md` (generated) and `reports/audit/ISSUE_REGISTER.md` (AUD-001
  to AUD-007, each with a reproduction command and an acceptance criterion).
- Findings: the six comparable Python/C pairs are identical; the specification's table widths and
  prose agree with the engine; `A21H_N9` is defined twice in C with **two different name strings**
  (AUD-001); `BZT_A21H.grid = 0` is patched to `1` by hand at six call sites (AUD-002); `K_SCALE`
  is duplicated as 148 in Python and C (AUD-003); C covers 2 of the 11 registered layouts
  (AUD-005).
- The audit also caught a hole in itself: the inventory printed `NOT FOUND` for a specification
  claim and still exited 0. It now fails (AUD-007).

### Phase 1 — one normative spec

- `spec/a21h14.json` is the single source of truth: fields, classes, BODY and ring formulas,
  specials, zone, rounding and tie rule, sort key, error model, `k_scale`.
- `tools/spec_gen.py` validates it (fields must tile the 32-bit word without overlap, the bias must
  be `2^(E-1)-1`, `k_scale` must equal `bias + M`, the zone must be `2^N`, the ring and BODY splits
  must each fill the payload) and emits:
  - `generated/a21h14_layout.py` and `generated/a21h14_layout.h` — constants and masks, each file
    stamped with the spec's SHA-256 and the generator version;
  - `spec/golden_vectors.csv` — 16 codes that the **spec** determines without a search: ±0, ±inf,
    NaN, min subnormal, max finite, integers, a value exact in two classes (1.5 — the tie rule
    picks BODY), a value only the uniform grid can carry (1.5 + 2^-22), overflow and underflow.
    Each row carries the value the spec says the code decodes to.
- The generator never reads the engine. `tests/test_spec_generated.py` is the other half: files are
  fresh, the engine's layout equals the generated one, and both the Python encoder/decoder and the
  native library reproduce every golden vector (encode *and* decode).
- CI runs `python3 tools/spec_gen.py --check` and `python3 tools/layout_inventory.py`.

### Why this matters

Two of the three bugs in this project's history (F-S8, F-S9) lived in a constant that existed in
more than one place. There are now three gates that fail on that class of mistake: the inventory,
the freshness check, and the golden vectors.

Tests: 272 passed, 1 skipped.

## 0.9.6 - 2026-12-31

The nearest-code lemma is now proved, not just verified (P0-F20 closed).

### Proof

`proofs/nearest_code.md` §5 is a complete case analysis for every binary64 input in the zone:

1. **The seed arithmetic is exact.** `u = x - floor(x)` and `1 - u` are exact in binary64
   (Sterbenz); `d·2^(g+2) ∈ [1, 2)` so subtracting `1` is exact (Sterbenz); scaling by `2^m2` is a
   power of two. Hence `rint(t)` is the exact nearest index of the level — no rounding anywhere
   before the comparison.
2. **The seed's level is the level that contains `d`.** Level `g`'s band is exactly
   `[2^-(g+2), 2^-(g+1))`, which is what `1021 - exponent(d)` selects; the two clamps only act
   outside the grid's reach (`d >= 1/4`, `d < 2^-33`).
3. **No level two or more steps away can win.** Its closest point is at least `2^-(g+1)` away,
   i.e. `2^(m2+2)` times half a step of the seed's level (worst case `2^m2 = 65536` for the finer
   side).
4. **The adjacent levels meet exactly one step apart**, so the only rival points that can win are
   the seed's code neighbours — which is the ±1 window, and the six candidates `bzt.c` searches.

### Tests

- `tests/test_proof_cases.py` — the algebra of steps 1-4 in exact `Fraction`s, for every level of
  both A21H variants: the two inequalities, the two identities, and the exactness of the double
  computation over 2,100 probes including every band edge and its `nextafter` neighbours.

### Docs

- `docs/PROOFS.md` P4: "verified" -> "proved", with the four steps and the residual limits named.
- `docs/MASTER_PLAN_GAP.md`: P0-F20 moves from **partial** to **fixed**.
- Claims ledger C56/C57.
- `README_UZ.md`: the nearest-code row now reads *proved*.

### Honest limit

The proof is human-checked. No Lean/Coq formalisation exists, and step 1 borrows IEEE binary64
semantics; on a platform with different rounding the seed must be recomputed in exact arithmetic.

## 0.9.5 - 2026-12-31

The master plan (30 Dec 2026) arrives: a proof note, a measurement protocol, and a gap report.

### Added

- `proofs/nearest_code.md` — the F-A20 note. Lemma 1 (adjacent levels are adjacent codes:
  `j_first(g) - j_last(g+1) = 1`) and Lemma 2 (the spacing halves at every boundary) are **proved**;
  the global nearest-code statement is **verified** over every Voronoi cell interior (8,388,608
  codes per grid, 0 violations) and explicitly **not** claimed as proved — the missing step is
  that the seed's level is never two away from the nearest level.
- `tests/test_proof_lemmas.py` — the executable half of that note: both lemmas checked over all 31
  level boundaries, plus the side-mirror identity and its centre-clamp exception.
- `benchmarks/native_protocol.py` + `profile_encode --reps/--raw` — the benchmark protocol the plan
  asks for: >= 30 repetitions, every sample kept, median/IQR/min/max/sd, and an environment
  manifest (CPU, cores, kernel, compiler, flags, commit, dirty flag). `docs/BENCHMARK_PROTOCOL.md`
  §8 records the run.
- `docs/MASTER_PLAN_GAP.md` — every P0/P1 item of the plan mapped to evidence in this repository
  with an honest status, plus the three next actions.
- `README_UZ.md` — the bilingual requirement, with the same claims and the same limitations table.

### Changed

- The fast path's refinement window is +-1, matching `bzt.c` (the reference) and the lemma. **No
  speed claim**: the protocol medians do not move (38.76 vs 38.64 ns, IQR 0.69).
- README test count corrected from a stale 142 to the measured 257.

### Measured (30 reps, AMD EPYC 9B14, gcc 14.2.0 -O2)

| path | median ns | IQR |
|---|---|---|
| hybrid in-zone | 38.84 | 0.69 |
| cents in-zone | 39.96 | 0.56 |
| integers in-zone | 14.75 | 0.16 |
| hull only in-zone | 5.89 | 0.36 |
| out-of-zone | 12.65 | 0.11 |

The ~1.1 ns gap between the two in-zone distributions is outside both IQRs and is **not
explained**; the +-2 -> +-1 refine cut did not close it. Recorded as open, not smoothed over.

## 0.9.4 - 2026-12-31

Tie hunting: the seam values that random tests structurally cannot reach.

### Added

- `benchmarks/tie_hunt.py` — builds the exact midpoint between a code and its neighbour on five
  seams (inside each ring grid, hull vs uniform, each ring grid vs BODY) and checks that the C and
  Python encoders agree and that the emitted code is canonical (minimum of error, class rank,
  payload parity, code) against a per-value rival set. `results/tie_hunt.csv`.
- `tests/test_tie_hunt.py` — the same generator on a small grid, for CI.

### Result

2 005 tie-seeking values: **0 cross-implementation differences, 0 non-canonical choices**. The
F-S8/F-S9 fixes hold across the general case, not just the two values that exposed them.

### Tried and rejected

- A branch-free level index (unconditional exponent extraction + clamps): correct, but 38.54 vs
  38.44 ns in-zone with ~4% run-to-run variance. Reverted; recorded in
  `docs/KNOWN_LIMITATIONS.md` §7 with the other negative results.

## 0.9.3 - 2026-12-31

The fused candidate pass — and the two encoder defects that only exact arithmetic exposes.

### Fixed

- **F-S8**: `ring_uniform` reported `err = 0` when the fraction rounded up past 1 and the
  candidate wrapped into the next integer. The true error is `1 - fp`, so the hybrid comparison
  believed the uniform code was exact and could beat a hull code 2000x more accurate:
  `1.9999999403953268` encoded as `0x40800000` (2.0, err 5.96e-8) instead of `0x0076FFFF`
  (err 2.8e-14). Invisible to 20k random parity values — the wrap band is 2^-23 wide.
- **F-S9**: the fast path compared candidate errors as doubles and never applied the payload-parity
  tie-break, so an exact tie kept the odd neighbour code while the format requires the even one
  (round-half-to-even). `ring_refine` now compares exact int64 residuals and breaks ties by
  (class rank, payload parity, code), matching `bzt.c` and the Python encoder.

### Changed

- `csrc/bzt_fast.c`: the ring geometry is one implementation — `ring_split_of`, `ring_hull`,
  `ring_uniform`, `ring_tie_less` — shared by both candidates instead of two calls each rebuilding
  the split and the level chain.

### Results (`make -C csrc profile`, same harness, before -> after)

| path | before | after |
|---|---|---|
| hybrid in-zone | 42.33 ns | 38.44 ns (-9.2%) |
| cents in-zone | 43.07 ns | 39.59 ns (-8.1%) |
| integers in-zone | 19.54 ns | 14.67 ns (-24.9%) |
| hull only | 8.23 ns | 5.76 ns (-30.0%) |
| out-of-zone | 12.51 ns | 12.59 ns (noise) |

### Verified

- `make -C csrc check`: 1.6M random values against the reference, 0 mismatches.
- `make -C csrc sanitize`: 1,000,000 decodes, 0 failed.
- `tests/test_native_parity.py`: 7 tests including the wrap band and the grid-midpoint ties.
- `benchmarks/window_cut.py`: 40,000 values, 0 differences; `indep-encode`: 0 disagreements.

## 0.9.2 - 2026-12-31

Encoder hygiene and a measured answer to "where does encode time go".

### Changed

- The ring search is now **+-1** (`modules/numeric/engine/a21.py`, `csrc/bzt.c`) instead of +-2.
  Not for speed — it measures as no change — but because +-1 is exactly the window that
  `benchmarks/ring_window.py` proved sufficient over the whole fraction space, while +-2 was one
  step wider than anything ever verified.
- `csrc/bzt.c`: the 2^52 scaling of the fraction is hoisted out of the candidate loop (3 fewer
  multiplies and roundings per encode). The reference path emits identical codes.

### Added

- `make -C csrc profile` (`csrc/profile_encode.c`) — the encoder split by input region: in-zone
  42.4 ns, integers 19.7 ns, hull-only 8.3 ns, out-of-zone 12.6 ns.
- `benchmarks/window_cut.py` + `tests/test_window_cut.py` — 40,000 awkward values through both
  windows, 0 differences.

### Notes

- The window experiment is closed: it is not the bottleneck, and `docs/KNOWN_LIMITATIONS.md` §6
  says so, so nobody repeats it.

## 0.9.1 - 2026-12-31

The brief's A22/A23 ablations, and P24's identity claim tested against the hardware.

### Added

- **`benchmarks/zone_split.py`** + `results/zone_split.csv` — error split by whether a value is
  inside the format's own zone. `a22`/`a23` (wider significand, narrower zone) are 2x/4x more
  accurate than `a21h14` inside their zone and 2x worse than binary32 / merely equal outside it.
- **`tests/test_p24_ieee.py`** — `p24.encode` against `struct.pack("<f", x)` on 20,000 random
  doubles and 20,000 random codes: bit-identical, subnormals and specials included.
- `a22`, `a23` added to the accuracy table (`results/accuracy.csv`: 78 rows, 6 formats).

### Notes

- P24 is a baseline and is documented as such: identical layout to IEEE binary32, so no novelty
  claim is made for it anywhere in `results/`.

## 0.9.0 - 2026-12-31

P1 audit: a second **encoder**, two real bugs it found immediately, and the ±2 ring window measured
over the whole fraction space instead of sampled.

### Added

- **`modules/numeric/independent_encode.py`** — an encoder written from the spec alone: `floor(log2)`
  and round-half-even for BODY, **bisection on the exact decode** for the ring (no seed, no ±2
  window, no shared constants), then the documented tie-break key. 20,820 values over 4 formats and
  13 datasets: **0 disagreements** with the engine (`results/independent_encode.csv`).
- **`benchmarks/ring_window.py`** + `results/ring_window.csv` — both ring maps re-derived in exact
  integers (checked against the engine's own `u_of_r`/`r_of_u` on 2,000 samples per grid), then
  every Voronoi cell interior of one representative cell per grid is scanned. 23.6M points, worst
  seed offset **1** against a window of ±2, **0 violations**. Translation invariance
  (`|(n+u(r)) − (n+u_x)| = |u(r) − u_x|`) is what makes one cell cover all 127.
- **`csrc/fuzz_decode.c`** and `make -C csrc sanitize` — ASan+UBSan build plus a random-code driver:
  1,000,000 codes × 5 formats = 5,000,000 decodes, **0 failures, 0 sanitizer reports**.
- **`tests/test_independent_encoder.py`**, **`tests/test_specials_layout.py`**,
  **`tests/test_ring_window.py`** — 28 new tests (suite: 207 → 235).
- **`docs/AUDIT_P1.md`** — F-S5, F-S6, the new evidence, and what is still open.
- CLI suites `indep-encode` and `ring-window`; CI runs the sanitizer fuzz and the ring-window sweep.

### Fixed

- **F-S5 (real bug).** `a21h14_n9` encoded ±infinity — and therefore every overflow — as
  `0x3FE00000`, which under E = 10, M = 19, bias 511 means **2^512**. The canonical-infinity code was
  hardcoded for the E = 8 layout in **both** the Python engine (`CANON_INF`) and the C core
  (`BF_V14_CANON_INF`), which is why the C↔Python parity suite could not see it. `canon_inf` is now
  derived from the layout (`0x3FF80000` for n9, `0x3FC00000` for the one-class-bit formats).
- **F-S6 (real bug).** The one-class-bit encoder kept the first candidate on an exact tie, so a tie
  could return an odd payload and break its own documented round-half-to-even. `_encode_ring` now
  compares `(distance, payload LSB, code)`.
- `A21H1H`/`A21H1U` gained `is_canonical` (previously absent, which made `self-test` silently report
  `False` instead of failing).
- `results/native_bench.csv` regenerated with the fixed library.

## 0.8.0 - 2026-12-30

P0 audit: every finding checked against the code, four verdicts reversed, four new defects found.

### Added

- **`modules/numeric/independent.py`** — a decoder transcribed from the spec, importing nothing from
  the engine. 400,000 random codes + every spec boundary: **0 mismatches**.
- **`tests/test_independent_decoder.py`**, **`tests/test_spec_constants.py`** — the decoder
  cross-check and the numeric constants the spec quotes.
- **`benchmarks/nearest.py`** + `results/nearest.csv` — brute-force optimality of the ±2 search:
  80,000 values, **0 counterexamples** (claim C38 stays `open`, because a search is not a proof).
- **`modules/numeric/legacy.py`** — `a21`, `a21_fix`, `a22`, `a23`, `a21h` registered, closing the
  registry gap against the C harness (F-A17).
- **`docs/AUDIT_P0.md`** — verdicts F-A13 … F-A21 with the command that decides each, new findings
  F-S1 … F-S4, and an L0–L6 maturity table.

### Fixed

- Spec: exact ring payload split, the `n = 0` divergence, a normative §1.1 for the one-class-bit
  formats, `2^-51` → `2^-50`, `2^-530` → `2^-529`.
- `benchmarks/exhaustive.py` now checks `canonical + noncanonical == checked_canonical` and refuses
  empty shards instead of trusting `codes` alone.
- `tests/test_native_parity.py` fails under `BZT_REQUIRE_NATIVE=1`, so CI can no longer lose the C
  path to a silent skip (F-A15). CI sets it.
- `.github/workflows/exhaustive.yml` — the 2^32 sweep nightly on `main` and on demand per format.
- Packaging: version `0.2.0` → `0.8.0`, dependency bounds, `core/py.typed`, classifiers, URLs.

## 0.7.0 - 2026-12-29

The ML question, answered at a scale that fits honestly.

### Added

- **`benchmarks/ml_task.py`** + `results/ml_task{,_summary}.csv`: a 2 -> 16 -> 4 MLP trained with
  the weights rounded through each format **after every SGD step** (four overlapping clusters,
  60 epochs, 5 seeds). A21H and fp16 are indistinguishable from float64 (0.2382 test loss, 0.917
  accuracy); the **bf16 control** loses 1.3 % (0.2412), which proves the harness has power.
  Verdict: at 32 bits the format is not an ML accuracy lever (claims C35 rejected, C36 accepted).
- 3 new tests (180 total); `benchmark --suite ml`.

## 0.6.0 - 2026-12-29

The paper draft and the 3-D field case.

### Added

- **`docs/PAPER.md`**: a full draft built only from numbers in this repository — abstract,
  format, decode/encode, error-bound propositions, method, all four ablations, ZFP comparison,
  speed, exhaustive verification, ML proxy, **negative results section**, threats to validity,
  related work and a reproduction appendix. No claim appears there that is not in the ledger.
- **`benchmarks/fields.py`** + `results/fields.csv`: three `48^3` fields (110,592 values) at the
  same `2^-20` bound. A21H + field-split needs **11.43 / 15.38 / 20.88** bits/value versus ZFP's
  **24.20 / 24.25 / 30.70**, and is 4x more accurate. This closes the "only 1-D arrays" objection.
- 4 new tests (177 total); `benchmark --suite fields` in the CLI.

## 0.5.0 - 2026-12-29

The last design question in the brief is answered: does the second class bit pay for itself?

### Added

- **`a21h1h` and `a21h1u`** (`modules/numeric/a21h1.py`): one class bit, 22-bit significand, and
  one ring grid each (hull / uniform). Correctly rounded (worst 0.5000 ULP, 0 of 6000 samples
  above half), specials, signed zero, subnormals, dyadic so `ExactSum` works.
- **`benchmarks/class_bits.py`** → `results/class_bits.csv`, six datasets x four formats.
- Verdict: the 1-bit uniform variant is 2x more accurate than `a21h14` on five of six datasets and
  exact on the adversarial set, but each 1-bit variant has a 4-8x failure mode, while `a21h14` is
  never worse than 4x the best. **The second class bit buys worst-case robustness** — kept, with
  numbers this time.
- 15 new tests (173 total).

### Fixed

- The 1-bit encoder's BODY significand rounding (the implicit leading bit was not removed) and the
  per-variant `ulp()` (a hull-only variant must not report the uniform grid's step).

## 0.4.0 - 2026-12-29

The state-of-the-art baseline release: the biggest hole in the evidence is closed.

### Added

- **ZFP 1.0.1 as a real baseline** (`compression/zfp.py`, optional `zfpy` dependency,
  `pip install -e ".[bench]"`). Measured in fixed-accuracy mode at the same `2^-20` absolute bound
  and in fixed-rate 8/16 modes, on six series, with the *measured* post-round-trip error.
- Result: at equal error bound, **A21H + zlib needs fewer bits than ZFP on 4 of 6 series**
  (`domain_simulation` 20.57 vs 29.11), and more on 2. At equal rate, fp16 is ~2x more accurate
  than ZFP on this data.
- 4 new tests (158 total); `results/compression.csv` grew to 48 rows.

### Notes

- SZ3, SPERR and MGARD are not installable in this environment (`pip install sz3` -> "No matching
  distribution"), so they remain gaps, recorded as such.
- The earlier "A21H compresses worse" claim is kept (it is true at equal raw bits) and joined by
  the equal-error-bound result, which points the other way on most series.

## 0.3.0 - 2026-12-29

The verification and ablation release. Two of the four open questions are now answered with
numbers, and one of the answers contradicts the design's own intuition.

### Added

- **Exhaustive 2^32 sweep in this repository.** `csrc/exhaustive.c` ported, `bzt-ec1 exhaustive`
  shards it, `results/exhaustive.csv` covers six formats: `codes = 4294967296`,
  `value_lost = 0` everywhere. Closes F-EC1-04, and measures the unreachable ring codes exactly
  (16,777,216 for `a21h14`, 0.39 % of the space).
- **Zone-width ablation** `a21h_n5..n9` (`F = 29 - N`), `benchmarks/zone_width.py`,
  `results/zone_width.csv`. Verdict: `N = 7` is the smallest width that keeps a `2^-20` promise up
  to 128, and the most precise among those that do; wider zones *lose* in-zone precision.
- **Field-split codec** `compression/split.py` (class/exponent/payload streams, zlib each), applied
  to both A21H and binary32. Verdict: it recovers 16 % for A21H on telemetry but binary32 improves
  too — the compression deficit is intrinsic. A21H wins on one of four series.
- 12 new tests (154 total): zone-width invariants, `a21h_n7` bit-identity with `a21h14`, split-codec
  round-trip and layout coverage.
- `results/REPORT.md` now carries the split rows; `docs/BENCHMARK_PROTOCOL.md` lists all seven
  suites.

### Fixed

- `ulp()` generalised over `(N, F, M, hull_s)` so the ablation variants report a correct ULP; the
  previous version hard-coded `F = 22`.

### Changed

- `docs/RESULTS_SUMMARY.md` gained sections 9-11 (exhaustive, zone width, field split) and the
  "what the numbers do not support" section was renumbered.
- `docs/CLAIMS_LEDGER.md` gained C21-C26, three of them rejected.
- `docs/BZT_RESEARCH_OPPORTUNITIES.md`: O1 and O5 now carry verdicts, not plans.

## 0.2.0 - 2026-12-29

Second session: the ecosystem layer. Nothing from 0.1.0 was removed or renamed; every addition is
covered by tests and leaves an experiment record.

### Added

- `selector/`: workload-driven format choice. Capability filter, exact measurement, requirement
  filter, ranking by measured speed, and a **safe fallback** to binary32 with the violated
  constraints listed. `bzt-ec1 select --dataset ... --max-abs ...`.
- `experiments/`: immutable JSON record per run (id, UTC, commit, dirty paths, hypothesis,
  method, dataset + checksum, environment, parameters, command, metrics, status, limitations,
  decision, artifacts). `bzt-ec1 experiment list|show|verify`.
- `ai_precision/`: int8, int4, int8/int4 per 32-value block, fp16, bfloat16, fp8 e4m3, fp4 e2m1,
  with the correct NaN/overflow layout per family (`nan_mode`). Fitted per dataset, because they
  must be.
- `compression/`: Gorilla XOR (lossless, exact bit count, round-trip verified), block floating
  point (lossy, error reported), and zlib over packed codes.
- `formats/`: public package with a ctypes bridge to the C path (`csrc/libbzt.so`).
- `csrc/`: the C implementation ported from BZT-CE32 v1.4.0 (`bzt.c`, `bzt_fast.c`,
  `selftest_fast.c`, `bench_v14.c`, `Makefile`). `tests/test_native_parity.py` compares 40,000
  cases bit for bit; `bzt-ec1 self-test` reports the parity.
- `benchmarks/`: quant, compression and Pareto suites; accuracy now reports RMSE, ULP error, L2
  norm error, `2^-20` bound violations and encode latency p50/p95/p99; datasets grew to 13 sets
  (5 synthetic distributions, 3 price-like, 3 domain-shaped, 2 adversarial) with SHA-256
  checksums.
- 42 new tests (142 total): selector, quantizers, compression, experiment records, extended
  metrics, native parity.
- Ten new documents, including `CLAIMS_LEDGER.md`, `GLOBAL_COMPUTING_SYSTEMS_AUDIT.md`,
  `BZT_RESEARCH_OPPORTUNITIES.md`, `PRIOR_ART_REVIEW.md`, `KNOWN_LIMITATIONS.md`,
  `BENCHMARK_PROTOCOL.md`, `RESULTS_SUMMARY.md`, `SECURITY_AND_ROBUSTNESS.md`,
  `RELEASE_CHECKLIST.md`, `MASTER_ARCHITECTURE.md`.

### Fixed

- `Format.ulp()` added: ULP computed from `code + 1` is wrong for any format whose code order
  differs from its value order. A21H's ULP was 2^11 too large at exact integers. Measured after
  the fix: at `100.0` one A21H ULP is `1.16e-10` against binary32's `7.63e-06`.
- Minifloat overflow layout: fp8 e4m3 and fp4 e2m1 do not reserve the whole top exponent for NaN.
  The old code saturated at half the correct value (fp4 at 3 instead of 6, fp8 at 224 instead of
  448).
- Experiment recorder parsed `git status --porcelain` paths one character too far, so every record
  looked dirty.
- `IntQuant` block mode reported per-tensor error (the index was not passed through).

### Measured, and published as losses

- A21H codes compress **worse** than binary32 codes under zlib: 28.56 vs 25.69 bits/value on
  telemetry, 32.22 vs 29.38 on price data.
- Gorilla XOR does **not** help on noisy float series: 33.0 bits/value against 32 raw.
- At equal bits, fp16/bf16/int8 beat A21H on error; A21H wins only at equal *storage*.

## 0.1.0 - 2026-12-29

First working ecosystem. Nothing is claimed beyond what `results/` and `tests/` contain.

### Added

- `core/`: the `Format` contract (encode / decode / validate / capabilities), a registry with
  declared-but-unavailable entries, exact error metrics, and the `bzt-ec1` CLI
  (`list-modules`, `inspect-format`, `encode`, `decode`, `self-test`, `test`, `benchmark`,
  `reproduce-report`).
- `modules/numeric/`: `a21h14` (BZT-A21H v1.4, ACCEPT), `a21h14_n9` (experimental), and the
  baselines `p24` (IEEE binary32, exact), `q1616`, `posit32` (es = 2). The engine is ported
  from BZT-CE32-bit21-bit24 v1.4.0 (commit `4c8f8d4`).
- `modules/compute/`: `ExactSum` (integer bins per exponent), `dot_codes`, `dot_values`,
  correctly rounded `add_codes` / `mul_codes` for every dyadic format.
- `modules/compression/`, `modules/ai/`: catalogue entries with reasons, no code.
- `benchmarks/`: seeded datasets, environment capture, 5-run timing with median/IQR, accuracy
  and speed suites, and a report builder that writes `results/REPORT.md` from a fresh run.
- `tests/`: 100 tests across unit, property, exhaustive-sample, fuzz, parity, regression,
  edge cases and CLI.

### Fixed

- Exact accumulation no longer reads IEEE binary32 fields for A21H codes (inherited defect
  F-A16 from BZT-CE32 v1.3): values go through `dyadic()`, so hull-ring codes with `g >= 6`
  accumulate exactly. Regression test: `tests/test_regression_fa16.py`.

### Documented, not fixed

- 0.4 % of A21H codes (ring class with `n = 0`) are redundant: BODY represents their values at
  least as well, and `encode` always prefers BODY. See `docs/KNOWN_ISSUES.md` F-EC1-01.
