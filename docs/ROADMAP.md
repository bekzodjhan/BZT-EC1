# Roadmap

Phases and exit criteria from the project brief, with the current status. A phase is done only
when its exit criterion is met *and* the evidence is in this repository.

| phase | goal | status | evidence / gap |
|---|---|---|---|
| **P0** audit | inventory the three repositories, pin commits, list defects and risks | **done** | `docs/AUDIT.md`, `docs/RESEARCH_LOG.md` |
| **P1** selection | ACCEPT / CONDITIONAL / EXPERIMENTAL / ARCHIVE / REJECT per component | **done** | `docs/AUDIT.md` scorecard |
| **P2** architecture | core API, registry, config, compatibility policy | **done** | `docs/ARCHITECTURE.md`, `core/` |
| **P3** integration | adapters, reference path, CLI, one command for everything | **done** | `bzt-ec1 list-modules / self-test / test / benchmark` |
| **P4** correctness | unit, property, exhaustive-sample, fuzz, parity, regression | **done** | 100 tests, `tests/` |
| **P5** fair benchmark | baselines, datasets, protocol, raw results | **first pass** | `docs/EXPERIMENT_PROTOCOL.md`, `results/`; missing cross-machine and real data |
| **P6** fix and optimise | root-cause fixes only, regression-free | **open** | C kernel port, `docs/KNOWN_ISSUES.md` F-EC1-02 |
| **P7** science | prior art, proofs, independent replication, ablations | **open** | `docs/PROOFS.md` M2, `docs/RELATED_WORK.md` |
| **P8** release | version, changelog, install docs, compatibility | **0.1.0 done** | `CHANGELOG.md`, `README.md` |

## Next, in order

1. **Port the C kernel** (P6). The reference encoder is 156 µs; the C implementation of the same
   algorithm is 44 ns. Acceptance: bit-identical output on 1e6 random values plus every code
   boundary, and `bzt-ec1 test --all` runs it.
2. **Port the exhaustive sweep** (P6). Acceptance: all 2^32 codes per format, `value_lost = 0`,
   wired into `bzt-ec1 test --all --exhaustive` (opt-in, ~25 min).
3. **Answer the geometry question** (P7). Zone width `N` in `{5,6,7,8}`, 1-bit vs 2-bit class
   field, `a21h14_n9` on the same tables. Acceptance: one table, one recommendation, the losers'
   numbers published.
4. **Decide F-EC1-01** (P7). Drop `n = 0` ring codes in the next format version, or extend the
   zone to `(0,1)` and accept worse relative error there. Acceptance: a specification change with
   a migration note.
5. **Real baselines for the ML question** (P7). fp16, bfloat16, tf32, a real model and a task
   metric. Acceptance: a table where A21 is compared to the formats ML actually uses.
6. **Compression module** (P6/P7). Only after a fair comparison against ZFP, SZ3, SPERR and
   MGARD on the same data with the same error bound. Until then the catalogue entry stays
   `unavailable`.

## Not planned

* A general float32 replacement: the measurements do not support it.
* Neural-network storage: measured negative, and closing that question needs the right
  baselines first.
* Hardware design: no consumer, and decode is not yet cheap enough to justify it.
