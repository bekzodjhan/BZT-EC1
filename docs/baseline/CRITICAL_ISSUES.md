# Critical issues — ranked, with reproducer, impact and owner phase

Severity follows the master specification's priority order: **silent wrong answer > proven-wrong
claim > broken gate > undocumented limitation > cosmetic**.

---

## P0-1 · exact accumulation silently misreads A21H codes — `F-A16`

**Repo** `BZT-CE32-bit21-bit24` @ `4c8f8d4` · **Severity** critical · **Status** ✅ **closed** — fixed in
CE32 by `319c27ec` (PR bekzodjhan/BZT-CE32-bit21-bit24#2) and already fixed here
**Owner phase** 1 (correctness freeze)

```python
from bzt_ce32.codecs import FORMATS
from bzt_ce32.arithmetic import ExactAccum
fmt = FORMATS['a21h14']; c = fmt.encode_frac(1.5)         # 0x2FF00000
acc = ExactAccum(); acc.add_code_product(c, c)
acc.exact                                                  # 225/1180591620717411303424 ≈ 1.906e-19
fmt.decode_frac(c) ** 2                                    # 9/4 = 2.25
```

`dot_exact_codes` / `ExactAccum.add_code_product` read sign/exponent/fraction at **IEEE binary32
offsets**. An A21H code is a different layout, so the value is silently reinterpreted: 19 orders of
magnitude wrong, no exception, no warning.

**Why it matters more than its blast radius.** Exact accumulation is the feature the format sells
(`dot`, `sum`, correctly rounded results). A wrong answer here is worse than a slow one, and the error
is invisible to any test that only checks "no exception".

**What closes it**
1. Back-port EC1's fix to CE32 (`modules/compute/exact.py` routes every code through `dyadic()`), or
   supersede CE32 with EC1 (§7 of `BASELINE_AUDIT.md`) — decision needed, either is acceptable, keeping
   both half-fixed is not.
2. Convert the two `xfail` tests into regression tests that must pass.
3. Add the type separation the master spec §7.1 asks for: a code is not a float; an API that accepts
   both must be typed differently and must raise on cross-format input.
4. Add the EC1 regression vector to CE32's suite: `dot([0x2FF00000],[0x2FF00000]) == 9/4`.

---

## P0-2 · the ring encoder raises on NaN and infinity — check `M6`

**Repo** `Bekzodjon-Teoriyasi` @ `5e75ae9` · **Severity** high · **Status** ✅ **closed** by `093a1d2a`
(PR bekzodjhan/Bekzodjon-Teoriyasi#4): typed `bzt3.ring.CodecError`; M6 verdict logic corrected
(it scored *any* `*Error` as FAIL, contradicting its own `fix` column)
**Owner phase** 1

`bztx/mathcheck.py` M6: `ring.encode(nan)`, `ring.encode(inf)` leak `ValueError`/`OverflowError`.
Measured verdict in `bztx/results/mathcheck.json`: `M6 FAIL`.

**What closes it**: either a typed `CodecError` (the encoded value set does not include NaN/Inf) or a
NaR code if the format wants one — the master spec §4.3 requires this to be *decided and documented*,
not left as an exception type. Then M6 must pass, and `test_ring_specials.py` must assert both branches.

---

## P0-3 · CI cannot fail on its own verification output

**Repo** `Bekzodjon-Teoriyasi` · **Severity** high · **Status** ✅ **closed** by `093a1d2a`:
`mathcheck.exit_status()` returns 1 on any FAIL, `run_all` propagates it, CI calls only
`run_all --quick`; `tests/test_verdict_gate.py` locks all four behaviours
**Owner phase** 1 (one-line fix, highest value per line in the whole audit)

`.github/workflows/ci.yml` runs `bztx.run_all --quick` and then prints the FAIL ids with `python3 -c`.
A print exits 0. So `M6 FAIL` ships green.

**What closes it**: `bztx.run_all` must return a non-zero exit status when any record is `FAIL`
(`CONDITIONAL` may stay non-fatal but must be listed), and the CI step must stop interpolating the
check into a print. A regression test then asserts `run_all` exits non-zero on a synthetic FAIL record.

---

## P1-1 · the CE32 parity test is environment-dependent, and CI never runs the real parity binary

**Repo** `BZT-CE32-bit21-bit24` · **Severity** high · **Status** open upstream (`F-A15`), reproduced today
**Owner phase** 1

`tests/test_v14_parity.py:37` uses `subprocess.run(["python3", ...])` — `PATH`'s interpreter, not
`sys.executable`. In a clean venv the generator dies on `ModuleNotFoundError: numpy`
(`bzt_ce32/codecs.py:8`), so the test fails; on the author's machine it passes. `AUDIT.md` F-A15 says
the test "skips in CI"; measured, it *fails*. Either way, `make check` and CI never build
`csrc/selftest_v14`, so the 263,886-vector C↔Python parity claim is not gated anywhere.

**What closes it**: `sys.executable`; build `selftest_v14` in CI; delete the `xfail`-style skip path;
record the resulting vector count in CI logs so the claim has a live number.

---

## P1-2 · a withdrawn claim is still on sale 20 lines below the withdrawal

**Repo** `Bekzodjon-BZT-X-QDI` @ `fb648e1` · **Severity** high · **Status** open
**Owner phase** 1 (documentation correctness, no code)

```
README.md:39  **WP-24's headline is withdrawn.** "Token at 5.25 bits ... beats int8" counted the
              mantissa and gave the exponent away.
README.md:59  2. **The product number.** `token` at 5.25 bits (0.656 B, 32.8 % of fp16) reaches
              top-1 0.9894 — above int8's 8.02-bit 0.9849, with 35 % less memory.
```

A reader who stops at §v0.29 leaves with the withdrawn claim. The master spec §2.1 requires such claims
to be marked `withdrawn/superseded` **in place**.

**What closes it**: a strikethrough/inline marker at every superseded sentence, a single
`CLAIMS.md` in the repo keyed by claim id (WP-13…WP-24 → superseded by v0.30), and a CI check that
refuses a retired phrase without an adjacent `superseded-by` tag.

---

## P1-3 · two A21H code bases, three claim sets, no normative spec

**Repos** CE32 + EC1 + Teoriyasi · **Severity** high · **Status** structural
**Owner phase** 2

CE32 v1.4 → EC1 is a port, not a fork, and the two have already diverged: EC1 fixed F-A16, defined
`fma`, added the Z family, a spec generator and a freshness gate; CE32 has the 2^32 sweeps, the C
comparator work and an `AUDIT.md` that EC1 does not have. Teoriyasi carries a third copy of the A21H
idea in `bztx`. Three sets of numbers, one owner, no machine-readable source of truth for two of them.

**What closes it**: the ADR in `BASELINE_AUDIT.md` §7, then Phase 2 (one `spec/*.json`, generated
headers and vectors, freshness gate in all repos, CE32 reduced to artifacts + pointer). **This is a
destructive-ish change and needs explicit approval.**

---

## P2-1 · documented test totals do not reproduce

**Repos** CE32, EC1 · **Severity** medium
CE32 documents "367 passed"; measured 366 + 1 failed (§2 of `TEST_BASELINE.md`). EC1 documented
504+2 in one environment and gives 507+1 in another. Both are symptoms of the same missing artefact: a
**pinned test environment** and a **committed baseline** of the numbers with the env that produced them.

---

## P2-2 · "32× better" without its domain

**Repos** CE32 (and any README quoting it) · **Severity** medium
The 32× is **absolute** error inside `[1,128)`. Relative error is 4× worse than binary32 outside
`[8,128)`, and matmul/MLP are 7–27× worse (CE32 `AUDIT.md` §6 table). EC1 states all three in
`KNOWN_LIMITATIONS.md` items 1–3; CE32's README still reads as a general precision claim.

---

## P2-3 · licence detection

**All four repos** · **Severity** low
GitHub reports `NOASSERTION` for every repository although each ships `MIT License, Copyright (c)
2026 Xudoyberdiyev Bekzodjon Xamroqul o'g'li`. Likely a modified template body. Phase 8 checklist item:
diff against the canonical MIT text, keep the copyright line, re-tag.

---

## P2-4 · independence of implementations

**All four** · **Severity** medium
EC1 has a genuine spec-derived decoder (`modules/numeric/independent.py`, decode-only, Python, A21H
family) and it has already caught three spec defects. There is no independent implementation in a
second language, none for the Z family, and no independent *arithmetic* anywhere — every arithmetic
implementation descends from one author's Python.

---

## Not issues (checked and clean)

| area | how | result |
|---|---|---|
| licences present | `head -3 LICENSE` in all four | MIT text in all |
| CI exists | `.github/workflows` in all four | present; shape differs (see inventory) |
| `.venv` / build artefacts not committed | `git ls-files` | clean in all four (CE32's `__pycache__` is untracked) |
| QDI proof harness has a negative control | `proofs/round_bound.py` | false claim → `sat`, as required |
| EC1 spec freshness gate | `tools/spec_gen.py --check` (in CI) | present and gating |
