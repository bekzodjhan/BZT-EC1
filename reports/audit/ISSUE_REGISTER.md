# Issue register (roadmap Phase 0)

Produced by auditing the repository against
`BZT_EC1_Professional_Execution_Roadmap_UZ_EN.docx` §17 (PHASE 0 — AUDIT ONLY). No code was
changed to produce this list. Each entry has a file reference, a command that reproduces the
observation, and an acceptance criterion.

Severity: **Critical** (silent wrong answer), **High** (no gate / no source of truth),
**Medium** (fragile, will break), **Low** (drift, documentation).

| id | severity | issue | repro | acceptance |
|---|---|---|---|---|
| AUD-001 | Medium | `A21H_N9` is defined twice in C, in two files, with **different `name` strings** (`"a21h14_n9"` in `csrc/bench_v14.c:25`, `"a21h_n9"` in `csrc/exhaustive.c:21`). The numbers agree today; the names do not, so CSVs and logs from the two harnesses label the same format differently. `csrc/exhaustive.c` also accepts both spellings as CLI arguments. | `python3 tools/layout_inventory.py` → "duplicated C symbols" | one definition (a shared `csrc/layouts.h`), or a CI check that the duplicated initialisers are byte-identical **and** a single name |
| AUD-002 | Medium | `BZT_A21H` carries `grid = 0` (uniform) because it is used as a payload-split template, while the hybrid's ring path needs `grid = 1`. Six call sites patch `grid` by hand (`csrc/bzt_fast.c:65,73,323,378,439` and the ring helpers). Any new caller that forgets the patch silently gets the uniform grid — the same failure shape as F-S8/F-S9. | `grep -n "grid = 1" csrc/bzt_fast.c` | a debug assert in `ring_hull`/`ring_uniform` (or a single `hybrid_grid(f, which)` constructor) so a wrong grid cannot compile/run silently |
| AUD-003 | Low | `K_SCALE = 148` (`modules/numeric/engine/v14.py:39`) and `V14_K_SCALE 148` (`csrc/bzt_fast.c:391`) are the same constant, derivable as `bias + M = 148`. Two hand-maintained copies of a derived number. | `grep -rn "K_SCALE" modules csrc` | derived from the layout, or generated (Phase 1) |
| AUD-004 | High | There is **no single source of truth** for the layout: the Python engine, the C structs and `docs/FORMAT_SPEC.md` are three hand-maintained copies. `tools/layout_inventory.py` now compares them, but nothing generates them and there are no cross-language golden vectors. | `python3 tools/layout_inventory.py` | roadmap Phase 1: `spec/a21h14.json` + deterministic generator + generated headers + golden vectors + CI freshness gate |
| AUD-005 | Medium | Cross-language coverage is 2 of 11 layouts: C defines `a21h14` and `a21h14_n9` only, while Python registers 11 (including the zone-width ablations `a21h_n5..n9`). A C-side regression in any ablation variant cannot be detected. | `python3 tools/layout_inventory.py` → "python layouts checked by no C symbol" | either generate the C layouts from the spec, or state in `docs/KNOWN_LIMITATIONS.md` that ablations are Python-only (done in Phase 1 docs) |
| AUD-006 | Low | `docs/FORMAT_SPEC.md` mixes the BODY field table (`28..21` = `E`) with the ring payload split (`28..22` = `n`, `21..0` = `r`) in one table plus prose. Both are correct, but the two layouts share the same bits, so a reader deriving a mask from the table alone can pick the wrong field. | read `docs/FORMAT_SPEC.md` §1 | two explicit tables (BODY and ring), each with its own masks; `tools/layout_inventory.py` parses both |
| AUD-007 | Low | The audit itself had a hole: `tools/layout_inventory.py` printed `NOT FOUND` for a specification claim and still exited 0. Fixed in this commit — a claim that cannot be found is now a failure. | `python3 tools/layout_inventory.py` before/after this commit | a spec claim that cannot be parsed fails the check |

| AUD-005 (update, v0.15.0) | C coverage was 2 of 12 layouts. Now `csrc/zfamily.c` implements `z4`, `z16`, `z64`, `z128` with bit-for-bit parity (`tests/test_c_zfamily.py`), so 6 of 12 layouts have a C path. The `a21h_n5..n9` ablations remain Python-only and are documented as such. | `tests/test_c_zfamily.py`, `csrc/bench_z.c` | partly closed |
| AUD-008 | **High (documentation, not data)** | `spec/a21h14.json` claimed the sort key is "monotone in value over the whole code space excluding NaN". It is not. The classes cover overlapping ranges (00 hull and 10 uniform both cover `[1,128)`, 01 BODY covers everything), so codes are grouped by class and the code order is the value order only *inside* a class. Canonical counterexample: `0x1fff9c1a` = 127.9999999998 < `0x200069aa` = 1.5e-40 in code order, opposite in value. `docs/PAPER.md` §7 already said the claims are per class, so the spec contradicted the paper. | `tests/test_order_claim.py`, `python3 tools/design_space.py` (the `monotone` column reads False for a21h14) | **fixed in v0.14.0**: the spec's `order` block now says "WITHIN one class only", carries the two counterexamples and the class-aware comparison recipe. No decode rule changed; the generated files are re-stamped |

## What was checked and found clean

| area | how | result |
|---|---|---|
| Python vs C layouts (6 pairs) | `tools/layout_inventory.py` | `E, M, N, F, hull_s, bias, emax` identical for all 6 |
| spec text vs engine | same tool, table widths and prose | class = 2, E = 8, F = 22, N = 7, bias = 127, uniform denominator `2^22` |
| canonical infinity per layout | `bf_encode_v14` on both layouts | `a21h14` → `0x3FE00000`, `a21h14_n9` → `0x3FF80000`, both decode to `inf` (the hardcoded-constant bug in this area is already fixed, with a comment at `csrc/bzt_fast.c:363`) |
| exact accumulation | `modules/compute/exact.py` | uses the format's `dyadic()` hook; `tests/test_regression_fa16.py` guards it |
| exhaustive driver accounting | `benchmarks/exhaustive.py` | `codes`, `value_lost`, `noncanonical`, `ok` reported separately |

## Not in this repository (roadmap scope, other repos)

BZT-CE32 as a standalone project, QDI/KV-cache, BZT-P/BZT-2L/BZT-R32, and the Kotlin/Android
copy of the layout. The roadmap's Phase 3 asks for a Kotlin or C++ independent decoder; the C
implementation here is a second implementation of the *encoder*, not an independent decoder
written from the spec.
| AUD-009 | **High** | The selector could not see the Z family. `selector/policy.py` shipped `DEFAULT_CANDIDATES = (a21h14, p24, q1616, posit32)`, so the product decision path never evaluated the fastest format in the repository: `bzt-ec1 select --max-abs 1.2e-7 --max-rel 1.2e-7` returned a21h14 and its violation list did not mention z128, although z128 meets both bounds. | `python3 -m core.cli select --max-abs 1.2e-7 --max-rel 1.2e-7` before/after; `tests/test_selector.py::test_z_family_is_a_candidate` | **fixed in v0.16.0**: the eight formats are candidates, `--candidates` exposes the set, and a 10% tie-break prefers the smaller relative error inside the timing noise floor |
| AUD-010 | Medium | The selector's timing column was biased against the Z family: `_measure` took the native path only `if fmt.name == "a21h14"`, so a21h14 was timed in C (648 ns) while z128 was timed through Python (6438 ns) — an 8x artefact that decided the ranking. | `python3 -m core.cli select --max-abs 1.2e-7 --max-rel 1.2e-7` (the z128 row shows 952 ns after the fix, not 6438) | **fixed in v0.16.0**: `_native_encoder(fmt)` covers a21h14 and all four Z members; a missing library reports `python` instead of mixing columns |

## v0.19.0 — bugs the C port of the arithmetic exposed

Writing a second implementation of `add/sub/mul/div/dot/sum` found five defects, all before the
branch was pushed. `tests/test_c_zarith.py` reports each one with a reproducing code pair, so they
are listed here with the case that caught them rather than as a story.

| id | severity | defect | how it was caught | fix |
|---|---|---|---|---|
| AUD-011 | High | `inf * inf` and an infinite term in `dot` returned NaN. The guard tested `ma == 0 \|\| mb == 0` ("the other operand is zero") but an infinite code carries no significand, so `ma` was 0 and the guard fired on infinity itself. | `test_dot_of_infinities_and_nans_matches_python`, `dot([inf, inf], [inf, inf])` | the guard now tests the operand *kind*, not its significand |
| AUD-012 | High | Every add/mul/div result that landed in the zone came out exactly 1.0 too large. The zone payload stores `(value - 1)·2^k`; the C encoder wrote `value·2^k` and never took the implicit 1 back out. | `test_sum_and_dot_match_python`, `sum` of five zone codes: C 109.4027214050293 vs exact 108.4027214050293 | payload is `q - 2^k`; the overflow test is `q >= 2^m·2^k` |
| AUD-013 | Medium | A non-canonical small-mode code (`E >= 127`) was pinned to `1 - 2^-21` instead of `1 - 2^-22`, the actual top of the mode. Python pins it in `decode`, so the two disagreed only for reserved codes. | `test_every_exponent_matches_python`, code `0x0FE00000` | significand `2^22 - 1` at scale `-22` |
| AUD-014 | **High** | `dot`/`sum` returned the *positive half* of the accumulator and never subtracted the negative half. Only mixed-sign inputs with cancellation were wrong, which is precisely the case exact accumulation exists for; a same-sign test would have passed. | `test_dot_of_infinities_and_nans_matches_python`, five-term dot with a 2^10 result from 2^150 terms | `zacc_finish` builds `pos - neg` before rounding |
| AUD-015 | Medium | Division chose its quotient width as `t = 64 + bl(b) - bl(a)`, which lets the quotient reach `2^65` and truncate in a `uint64_t`. Wrong in the last bit for some operand pairs. | `test_operation_matches_python[div-*]` | `t = 63 + ...`, quotient in `(2^62, 2^64)` |
| AUD-016 | Medium | A dynamic-base accumulator shifted its own contents whenever a smaller-scale term arrived, and that shift was the only path that lost bits (a 450-bit-wide test case). Replaced rather than repaired: the accumulator is now fixed point at `2^-294`, so nothing already accumulated ever moves. | same five-term dot; the shift path is gone | `ZACC_BASE = -2·(bias + M - 1)` |

The value of AUD-014 is the shape of it: the port was checked against the Python reference on
19,200 random pairs per member-op combination *and* still shipped a bug that only a cancelling sum
reveals. Uniform random operands are not a test of an exact accumulator.
