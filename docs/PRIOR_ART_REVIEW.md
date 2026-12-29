# Prior-art review

**Status: not performed.** This file records the plan, the search that was done incidentally, and
the rule that follows from it: **no novelty claim is made anywhere in this repository** until a
systematic search exists.

## What was searched (incidental, not systematic)

Reading done while writing `docs/RELATED_WORK.md`: the IEEE 754-2019 standard's binary formats,
the Posit Standard 2022 (es = 2), Kulisch/Quire accumulators, the OCP MX FP8/FP4 specifications,
and the ZFP/SZ3/SPERR/MGARD families. These were used to *implement baselines correctly*
(e.g. the E4M3 NaN layout and the E2M1 saturation point), not to establish priority.

## What was not searched

| source | status |
|---|---|
| Google Scholar, arXiv, Crossref | not searched |
| IEEE Xplore, ACM DL, Springer | not searched |
| patent databases (Espacenet, Google Patents, USPTO) | not searched |
| standards bodies beyond IEEE 754 and OCP MX | not searched |
| GitHub code search for adaptive/zone formats | not searched |

## The search that must happen before any novelty claim

1. **Keywords**: "adaptive precision floating point", "tapered precision", "absolute error
   zone", "near-integer quantization", "two-level significand", "class bit format",
   "fixed-point zone floating point", "hybrid fixed/float representation", "exact accumulation
   dyadic".
2. **Inclusion**: a format or algorithm that (a) stores an integer part explicitly, (b) uses a
   class or tag field to select a quantization grid, or (c) guarantees an absolute error bound
   over a value range.
3. **Exclusion**: formats that only taper precision by magnitude (posit and relatives) without an
   absolute-error zone.
4. **Per-work record**: date, authors, venue, DOI/URL, idea, difference from A21H, limitation,
   relation.
5. **Then** ask an independent reader to check the closest three works against this repository's
   specification.

## Working list of the closest known work (to be verified)

| work | date | idea | difference from A21H | verified? |
|---|---|---|---|---|
| IEEE 754-2019 binary32 | 2019 | sign/exponent/fraction, relative precision | no absolute zone, no class field | yes (implemented as `p24`) |
| Posit Standard 2022, es = 2 | 2022 | tapered precision, regime bits, NaR | precision tapers with magnitude; no absolute zone; no infinity | yes (implemented as `posit32`) |
| Kulisch accumulator / Quire | 1970s-2010s | exact dot product via a wide accumulator | orthogonal: A21H is a format, this is an accumulator; both are used together here | yes (implemented as `ExactSum`) |
| OCP MX (FP8 E4M3, FP4 E2M1) | 2023 | 8/4-bit minifloats, shared exponent blocks | tiny storage, no exactness; used here as baselines | yes (implemented as `ai_precision`) |
| Block floating point | long-standing | shared exponent per block | absolute error set by block peak, not by value | yes (implemented as `bfp`) |
| ZFP, SZ3, SPERR, MGARD | 2014-2023 | error-bounded array compression | array-level, not scalar; not installed here | no |

## What can be said today

* The **components** are not new: BODY is binary32 with 21 bits; ring grids are fixed point;
  class tags are used in tagged formats; exact accumulation is Kulisch's idea.
* The **combination** — a two-bit class field selecting between a hull grid (keyed on distance to
  the nearest integer) and a uniform grid inside a fixed zone, closed under a dyadic form so that
  exact accumulation works for every code — is described here and, as far as this repository
  knows, not published. "As far as this repository knows" is not a novelty claim.
* Any future paper must cite the search in this file, with dates and the inclusion/exclusion
  criteria actually applied.
