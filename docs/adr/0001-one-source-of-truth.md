# ADR 0001 — one normative spec, four repositories, no silent forks

**Status** accepted · **Date** 2026-12-31 · **Deciders** Xudoyberdiyev Bekzodjon Xamroqul o'g'li
(approved the Phase 0 audit and this ADR) · **Supersedes** none · **Superseded by** none

## Context

The Phase 0 audit (`docs/baseline/BASELINE_AUDIT.md`) measured four repositories. The finding that
changes the plan is structural, not numeric:

**BZT-EC1 is the port of `BZT-CE32-bit21-bit24` v1.4.0.** `AGENTS.md` cites `4c8f8d4`, which is
exactly the audited head of the CE32 repository. What looked like four independent efforts is:

| repository | what it actually is |
|---|---|
| `BZT-CE32-bit21-bit24` | the original A21H implementation, **18 commits, no tags, no `pyproject.toml`**, 130 files |
| `BZT-EC1` | its port: the same A21H plus a Z family, a generated `spec/`, a C arithmetic port, and CI gates |
| `Bekzodjon-Teoriyasi` | a research programme (BZT-R, BZT-P, BZT-2L, and a third copy of the A21H idea in `bztx`) |
| `Bekzodjon-BZT-X-QDI` | an experiment programme (micro-float, BFP, bit allocation, KV cache) |

The two A21H code bases have already diverged, and the audit found the consequence in the first
hour:

- EC1 fixed the silent wrong answer in exact accumulation (F-A16: `dot([1.5],[1.5])` returned
  `1.906e-19` instead of `2.25`). **CE32 still had it**, pinned by two `xfail` tests, and CE32 is
  the repository the master specification names first.
- Conversely CE32 holds assets EC1 lacks: the 2³²-code sweeps, 263,886 C↔Python encode vectors,
  the 17,498 binary64-inseparable ordering pairs, and an `AUDIT.md` (F-A1…F-A21) that EC1 does not
  have.

Two normative sources with one owner, one timeline and no generated link between them is the defect
that produces every other defect quietly: a fix lands in one and the published claim is tested in
the other.

## Decision

1. **EC1 is the normative code base.** It is the CE32 lineage *plus* the gates: `spec/` with a
   generator and a freshness check, C arithmetic with bit-for-bit parity, ASan/UBSan fuzz in CI,
   `BZT_REQUIRE_NATIVE=1`, and the F-A16 fix.
2. **CE32 becomes an artifact and history repository.** It keeps its sweeps, its C sources, its
   `AUDIT.md` and its git history. It stops carrying a second Python reference implementation: a
   `SUPERSEDED.md` pointer at the top of its README, archived tags, and its artifacts referenced by
   checksum from EC1. **No file is deleted and no history is rewritten.** (Phase 1 has already
   fixed F-A16 and F-A15 there, so CE32 is correct on its own terms and can be frozen honestly.)
3. **Teoriyasi remains the theory repository.** It holds the honest gap register (`GAPS.md`) and the
   `mathcheck` check set; it is where the ring model, the BZT-P bound and the compression claims
   live. It must not carry a fourth A21H implementation — `bztx`'s copy is a comparison baseline and
   must be labelled as such.
4. **QDI remains an experiment repository.** Its `CLAIMS.md` is now the model for the other three:
   every claim has an id, a status, and a retraction marker in place.
5. **One machine-readable spec, generated consumers.** `spec/*.json` in EC1 is the only source for
   the A21H family (and, after B-09, for the Z family). Generated artifacts: C headers, test
   vectors, the layout table in `docs/FORMAT_SPEC.md`. A drift test fails the build when a consumer
   disagrees with the spec.
6. **Monorepo: not yet, and not as the first move.** A single repository is a *consequence* of one
   spec, not a substitute for it. Once B-09/B-10 land and EC1 owns the normative spec, the merge
   decision is cheap and reversible; before that it would only relocate the divergence.

## Consequences

**Good**

- One place to fix a codec bug, one place to regenerate a table, one definition of a code's meaning.
- The C↔Python parity claim and the exhaustive sweeps stay available without a second Python engine.
- The four repositories keep their distinct roles: code, theory, experiment, artifacts.

**Costs and risks**

- CE32 users (if any) must be pointed at EC1; the pointer must be unmissable, not a footnote.
- EC1 must *import* the CE32 artifacts (checksums + provenance) or the 2³² evidence is lost in
  practice; that is Phase 5 work (B-19), and until it lands the evidence is "upstream, unverified
  here" — which is what `docs/baseline/CLAIMS_REGISTER.md` already says (C-001, N-01).
- The theory repository's `bztx` A21H copy must be labelled a baseline; if it silently becomes a
  third normative source again, this ADR has failed.

## Rejected options

| option | why rejected |
|---|---|
| **Merge everything now** | the master specification forbids it before baseline + ADR, and it is right: a monorepo with two normative specs and three claim sets is just a bigger surface for the same drift |
| **Make CE32 normative instead** (it is named first by the prompt) | it has no tags, no `pyproject.toml`, no spec generator, no native-requirement gate, and 9 open defects; EC1 has the same code plus the gates. Normative status should follow the gates, not the file order |
| **Keep both as peers with a sync script** | a sync script between two hand-maintained sources has the same failure mode as manual sync, only later; and it would have to encode the divergence policy that this ADR states once |
| **Freeze CE32 without fixing F-A16** | that would archive a silent wrong answer as the reference for the sweeps it holds |

## Migration order

1. **B-08 (this ADR)** — decision recorded, nothing moved.
2. **Phase 1 (done)** — CE32 F-A16/F-A15 fixed, so the frozen artifact is correct.
3. **B-09/B-10 (Phase 2)** — the canonical `spec/*.json` covers both CE32 layouts and the Z family;
   a drift test compares CE32's constants against it; golden vectors are generated once and shared.
4. **B-19 (Phase 5)** — EC1 imports the CE32 artifacts with checksums and provenance.
5. **`SUPERSEDED.md`** — only after step 4, so no reader is sent to a pointer with nothing behind it.
6. **Monorepo decision** — after step 5, as its own ADR.

## Verification of this ADR

| claim in this ADR | how it is checked |
|---|---|
| EC1 is the CE32 port | `AGENTS.md` cites `4c8f8d4`; the audit file `docs/baseline/BASELINE_AUDIT.md` §1.1 |
| CE32 has no tags / no `pyproject.toml` | `git tag` empty, `ls pyproject.toml` missing (`REPOSITORY_INVENTORY.csv`) |
| EC1 gates | `.github/workflows/ci.yml`: C build, ASan fuzz, `tools/spec_gen.py --check`, `BZT_REQUIRE_NATIVE=1` |
| CE32 F-A16/F-A15 fixed | `tests/test_v14_exactdot.py`, `tests/test_v14_parity.py`; 373 passed |
| QDI claims register model | `CLAIMS.md` + `scripts/check_retired_claims.py` in `Bekzodjon-BZT-X-QDI` |
