# Known issues

Every entry: id, severity, status, impact, reproduction, and what would close it.
`fixed` means a test pins it. `open` means it is real and not fixed.

## F-EC1-01 — 0.4 % of A21H codes are unreachable by `encode` (documented, by design)

**Severity** low (design property, not a defect in the decoder) · **Status** open, pinned by a test

Ring codes with `n = 0` decode to values in `(0,1)`. `encode` never emits them: below 1 the
BODY class is at least as accurate, and the encoder always picks the better code.

```
encode(decode(0x2AE291))  -> 0x2FDFFB8A (BODY)
decode(0x2AE291)          = 0.9997277930378914
decode(0x2FDFFB8A)        = 0.9997277259826660     (differs by 6.7e-8, relative 6.7e-8)
```

**Impact** `encode(decode(c)) == c` is false for those codes; the value moves by at most one
BODY ulp (2^-22 relative) and never to a worse code. No value is lost: every such value is
representable at least as well in BODY.

**Why it is not "fixed"** BODY is provably never worse for `|x| < 1` (its relative error is
2^-22, so its absolute error is at most `|x|·2^-22 <= 2^-22`; the ring's absolute error is
2^-23 but its relative error at `x = 0.1` would be 1.2e-4). Making the encoder emit ring codes
below 1 would *hurt* small values. The honest fix is in the specification: either extend the
zone to `(0,1)` and accept worse relative error there, or state that ring codes with `n = 0`
are redundant. **Recommendation for v1.5: drop the `n = 0` ring codes from the value set**,
which removes 8.4 M redundant codes and makes `encode ∘ decode` the identity.

**Pinned by** `tests/test_numeric_roundtrip.py::test_reencoding_a_decoded_value_preserves_it`

## F-EC1-02 — the encoder is slow in Python

**Severity** medium · **Status** open

156 µs per encode (median, `results/speed.csv`), 40× slower than the `p24` oracle in the same
language, because every candidate is an exact `Fraction`. The C implementation of the same
algorithm in BZT-CE32 v1.4 does 44 ns. Nothing here claims speed.

**Closes when** a C kernel is ported with a parity test against the Python reference (P6).

## F-EC1-03 — compression and AI modules are absent

**Severity** medium (scope gap) · **Status** declared

`bzt-p`, `bzt-2l`, `qdi`, `kv-cache` are registered as unavailable with reasons.
`bzt-ec1 list-modules` shows them; `get()` raises `ModuleUnavailable`.

**Closes when** each candidate has a fair comparison on the same data and the same error bound
(ZFP / SZ3 / SPERR / MGARD for compression; INT8 / INT4 / FP16 / BF16 for AI), as required by
`docs/EXPERIMENT_PROTOCOL.md`.

## F-EC1-04 — the exhaustive sweep lives in another repository

**Severity** medium · **Status** open

This repository samples 200,000 codes per format. The full 2^32 sweep (stride 1, all formats,
`value_lost = 0`) exists in BZT-CE32 (`csrc/exhaustive`) and is cited, not re-run.

**Closes when** the C harness is ported and wired into `bzt-ec1 test --all`.

## F-EC1-05 — speed numbers come from one machine

**Severity** low · **Status** open

Median of 5 runs on one CPU (AMD EPYC 9B14, 4 cores). No cross-machine comparison, no
cold/warm variance, no CI variance. The IQR is reported next to every number so the reader can
judge.

## F-EC1-06 — `u = 2^-33` is not representable

**Severity** low · **Status** documented

`r = 0` is reserved for `u = 0`, so the finest hull offset `2^-33` has no code: the smallest
non-zero offset is `2^-33(1 + 2^-16)`. Consequence: `encode(1 + 2^-33)` returns a value that
differs by `2^-49`.

```
encode(1 + 2^-33) -> 0x400001 -> 1 + 2^-33 + 2^-49
```

**Closes when** the specification states it (it does: `FORMAT_SPEC.md` "plus u = 0 at r = 0")
and a test asserts it (it does: `tests/test_regression_fa16.py::test_every_hull_exponent_is_exact`
iterates all 32 hull levels).

## Inherited from BZT-CE32

| id | what | status here |
|---|---|---|
| F-A16 | exact accumulation read binary32 fields and silently misread A21H codes | **fixed**, regression test `tests/test_regression_fa16.py` |
| F-A10 | posit32 baseline saturated every underflow to `maxpos` | fixed in BZT-CE32 v1.4; the ported engine carries the fix |
| F-A20 | the encoder's nearest-code property is sampled, not proved | open, see `docs/PROOFS.md` M2 |
| F-A13 / F-A15 | the exhaustive driver and CI gaps in BZT-CE32 | not applicable here; tracked there |
