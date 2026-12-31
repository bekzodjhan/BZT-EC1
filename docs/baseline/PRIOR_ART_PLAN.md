# Prior-art plan — what must be searched before the word "novel" is used

**Status: not performed.** No novelty claim is made in this repository, in any of the three audited
repositories, or in this audit. `docs/PRIOR_ART_REVIEW.md` already says the same thing for EC1; this
file is the cross-repository version and adds the search that the master specification §12 requires.

## 1. Why this is a hard gate and not a formality

Three claims in the tree are of the shape "nobody has done this":

| claim | where it wants to live | current evidence |
|---|---|---|
| a 32-bit format with a dedicated absolute-error zone around integers | A21H / CE32 / EC1 | none — no search performed |
| exact accumulation over a *hybrid* layout (fixed-point zone + tapered ring) | EC1 `dot`/`sum` | Kulisch/quire accumulators are known prior art for *pure* fixed point; the hybrid case is unsearched |
| adaptive per-token bit allocation beating uniform at equal total bits | QDI | KIVI / KVQuant / ZipCache are known neighbours; the specific "currency in the KL" framing is unsearched |

If any of these is pre-existing, the honest outcome is a citation and a narrower claim, not a retreat —
the measurements (C79–C83, P-01, Q-01) survive regardless of priority.

## 2. Sources that must be searched (in this order)

| # | source | access method | why |
|---|---|---|---|
| 1 | arXiv (cs.AR, cs.MS, cs.LG, math.NA) | API `export.arxiv.org/api/query` | fastest route to numeric-format and KV-cache work |
| 2 | IEEE Xplore | web/DOI metadata | IEEE 754 revisions, tapered precision, posit hardware |
| 3 | ACM DL | web/DOI metadata | ARITH symposium, ICS, ASPLOS |
| 4 | OpenReview | API | NeurIPS/ICLR quantization work that never reached a journal |
| 5 | Google Scholar / Semantic Scholar | API (`api.semanticscholar.org`) for citation chains | forward/backward citation of the two anchor papers |
| 6 | Patent databases | Espacenet, Google Patents, USPTO full-text | a format with a class field is patentable-shaped; check before publishing |
| 7 | GitHub code search | `gh search code` | prior implementations of "adaptive precision", "tapered float", "zone format" |
| 8 | Standards bodies | IEEE 754-2019, OCP MX (FP8/FP6/FP4), Posit Standard 2022 | the baselines already implemented here |

## 3. Query sets

**Numeric format (A21H / CE32 / EC1)**
`adaptive precision floating point`, `tapered precision`, `variable precision floating point`,
`absolute error bound floating point`, `fixed-point zone floating point`,
`hybrid fixed float representation`, `two-level significand`, `class bit numeric format`,
`near-integer exact representation`, `decimal-adjacent binary format`, `exact accumulation dyadic`,
`Kulisch accumulator`, `quire posit`, `PT-Float`, `block floating point MX`.

**Compression (BZT-P / BZT-2L)**
`error-bounded lossy compression`, `SZ3`, `ZFP`, `MGARD`, `SPERR`, `QoZ`, `VIREL`,
`predictive residual coding`, `lattice vector quantization`, `entropy coding error bound`,
`bit-plane coding scientific data`.

**QDI**
`KV cache quantization`, `KIVI`, `KVQuant`, `ZipCache`, `mixed precision KV cache`,
`token salience quantization`, `attention sink quantization`, `bit allocation under a budget`,
`KL-divergence-optimal quantization`, `activation outlier`.

**Ring (BZT-R)**
`floating point transform`, `interval representation`, `logarithmic number system`,
`coordinate encoding numeric`, `ring algebra representation`.

**Quantum (must be classified, not claimed)**
`quantum-inspired optimization`, `quantum arithmetic circuit`, `reversible arithmetic`,
`quantum information encoding numeric`.

## 4. Inclusion rule (what counts as prior art)

A work is prior art for a claim if it (a) stores an integer part explicitly **and** (b) gives the
fractional part more precision than a uniform float of the same width **and** (c) makes a numeric
claim about the result. Anything weaker is related work, not prior art.

## 5. Novelty matrix — the artefact this plan produces

One row per candidate work, one column per attribute; the claim is only made if the "difference"
column is non-empty **and** the difference is measured:

| work | year | authors | core idea | domain | guarantee | benchmark | how BZT differs | citation |
|---|---|---|---|---|---|---|---|---|

## 6. Stop conditions

- A prior work matches the inclusion rule → the corresponding claim is downgraded to "engineering
  contribution with citation", PR to `docs/RELATED_WORK.md` + `CLAIMS_LEDGER.md`, and the paper's
  contribution section is rewritten **before** submission.
- A patent is found in the same space → stop publication, escalate to the owner, do not publish
  (master spec §14).
- No prior art found after all eight sources → the claim becomes "no prior art found in the eight
  sources searched on <date>", never "first" or "novel" without qualification.

## 7. Cost estimate

| step | effort |
|---|---|
| arXiv + Semantic Scholar sweeps with a stored query log | 1 day |
| IEEE/ACM/OpenReview metadata pass on the shortlist | 1 day |
| patent sweep | 0.5 day |
| GitHub code search | 0.5 day |
| matrix + claim downgrades + PRs | 1 day |
| **total** | **~4 working days**, Phase 7 in the roadmap |
