# Roadmap

Phases from the brief (§17), with the status of each and the evidence that closes it. A phase is
done only when its exit criterion is met *and* the evidence is in this repository.

| phase | goal | status | evidence / gap |
|---|---|---|---|
| **P0** read-only audit | three repositories, commits, tests, benchmarks, docs | **done** | `docs/AUDIT.md`, `docs/RESEARCH_LOG.md` |
| **P1** claims & risk register | claims, bugs, scientific/security risk, dependencies | **done** | `docs/CLAIMS_LEDGER.md` (20 rows), `docs/KNOWN_ISSUES.md` |
| **P2** global systems / prior art | formats, papers, standards, code, patents | **partial** | `docs/GLOBAL_COMPUTING_SYSTEMS_AUDIT.md` done from local evidence; `docs/PRIOR_ART_REVIEW.md` states the search is **not** done |
| **P3** reproduction | re-run the important results on a clean tree | **done** | `./scripts/reproduce.sh`, `bzt-ec1 experiment verify` |
| **P4** module triage | correctness, benefit, speed, memory, energy, maturity, novelty | **done** | `docs/AUDIT.md` scorecard (energy not scored: not measured) |
| **P5** architecture | core API, metadata, error contract, selector | **done** | `docs/MASTER_ARCHITECTURE.md`, `selector/` |
| **P6** minimal integration | only modules that pass the bar, behind a flag | **done** | ACCEPT set = A21H + compute + native path; the rest is baseline or unavailable |
| **P7** full validation | unit/property/fuzz/exhaustive/parity/benchmark/robustness | **done (single machine)** | 154 tests, 40,000-case parity, **full 2^32 sweep in-repo** (`results/exhaustive.csv`); cross-platform still open |
| **P8** scientific paper | method, proofs, experiments, limits, reproducibility package | **mostly measured, not written** | four ablations now have numbers (zone width, class bits, field split, ZFP); the paper text itself is not started |
| **P9** external review / release | independent review, then release candidate | **blocked** | no external reviewer; no tag or release created (needs explicit permission) |

## Done in v0.3.0 - v0.5.0

1. ~~Exhaustive sweep in-repo~~ — `bzt-ec1 exhaustive`, six formats, `value_lost = 0` (F-EC1-04 closed).
2. ~~Zone-width ablation~~ — `N = 5..9`; `N = 7` is the smallest width that keeps the promise and the
   most precise among those that do. Wider zones *lose* in-zone precision.
3. ~~1-bit class variant~~ — `a21h1h`/`a21h1u`; the second bit buys worst-case robustness.
4. ~~Stream-split codec~~ — recovers 16 % on telemetry but binary32 improves too: rejected.
5. ~~Real baselines~~ — **ZFP 1.0.1** measured at equal error and equal rate; A21H + zlib needs
   fewer bits on 4 of 6 series. SZ3/SPERR/MGARD are not installable here; GPTQ/AWQ and a real
   transformer are still missing.

## Next five steps, in order

1. **Write the paper** (P8). The four ablations and the ZFP comparison are the skeleton; the
   remaining gap is prose, figures and a reviewer.
2. **3-D fields at scale** (P8). ZFP and A21H were compared on 400-600 element 1-D arrays only;
   compression behaviour on a real 3-D field is unknown.
3. **One transformer, end to end** (P8). INT8/FP16/A21H on perplexity and a task score. A tiny MLP
   with in-loop quantization and a bf16 control is now in (`benchmarks/ml_task.py`) and shows no
   accuracy effect at 32 bits; a transformer is still needed before any model-level claim.
4. **Cross-machine timing** (P7). Every speed number in this repository comes from one machine.
5. **Prior-art review** (P8). No novelty is claimed until someone has read the literature; this is
   the only item on the list that can be done without hardware.

## Not planned

* A general float32 replacement: the measurements do not support it.
* Neural-network storage: measured negative at equal bits.
* Hardware design: no consumer, and the decode cost is not the bottleneck yet.
* Energy claims: no meter, therefore no claim.
