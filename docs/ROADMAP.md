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
| **P8** scientific paper | method, proofs, experiments, limits, reproducibility package | **not started** | `docs/RESULTS_SUMMARY.md` + `docs/CLAIMS_LEDGER.md` are the raw material |
| **P9** external review / release | independent review, then release candidate | **blocked** | no external reviewer; no tag or release created (needs explicit permission) |

## Next five steps, in order

1. **Exhaustive sweep in-repo** (P7). Port `csrc/exhaustive.c`, run all 2^32 codes for the five
   formats, wire it behind `bzt-ec1 test --all --exhaustive`. Closes F-EC1-04.
2. **Zone-width ablation** (P8). `N ∈ {5,6,7,8}` on the same 13 datasets. Closes O1 and gives the
   paper its central table.
3. **1-bit class variant** (P8). Test whether the second class bit pays for itself (O2).
4. **Stream-split codec** (P7/P8). Split class/exponent/payload, then zlib: the one direction that
   could turn A21H's compression loss into a win (O5).
5. **Real baselines** (P8). Install ZFP/SZ3/SPERR/MGARD and one transformer with INT8/FP16
   quantization; without them no compression or ML claim can be made.

## Not planned

* A general float32 replacement: the measurements do not support it.
* Neural-network storage: measured negative at equal bits.
* Hardware design: no consumer, and the decode cost is not the bottleneck yet.
* Energy claims: no meter, therefore no claim.
