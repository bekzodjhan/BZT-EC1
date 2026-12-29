# Related work, and what is actually new here

This file exists to keep the novelty claim small. Nothing below is a literature survey; it is
the set of ideas the design touches, with the honest difference stated.

| line of work | core idea | relation to A21H | what is *not* new |
|---|---|---|---|
| IEEE 754-2019 (binary32/64) | sign, biased exponent, hidden-bit significand, gradual underflow | A21H's BODY class is binary32 with a 21-bit significand; the specials follow the standard | almost everything about BODY |
| Posit (Gustafson, 2017; es = 2) | tapered precision, regime bits, one NaN, no infinity | both spend bits on a variable structure instead of a fixed exponent; A21H's ring class is *absolute* quantization, posit is always relative | tapered precision as an idea |
| Tapered / adaptive precision formats (PT-Float and relatives) | precision varies with magnitude | A21H varies the *quantization step* with the distance to the nearest integer, not with magnitude | variable precision |
| Kulisch accumulator / Quire | exact dot product by widening the accumulator | `modules/compute` is a Kulisch-style accumulator implemented with integer bins per exponent | exact accumulation as an idea |
| Fixed point (Q16.16 and friends) | uniform absolute step | A21H inside `[1,128)` behaves like a fixed-point format whose step is `2^-23`; outside it behaves like a float | uniform absolute steps |
| ZFP, SZ3, SPERR, MGARD | error-bounded lossy compression of arrays | none: A21H is a scalar format, not a compressor | - |
| INT8 / INT4 / FP16 / BF16 quantization | low-bit neural-network storage | none: A21H is measured to be *worse* than binary32 for matmul/MLP | - |

## What may be new (stated as a design description, not a priority claim)

1. **A two-bit class field that selects between two absolute grids** (a fine "hull" grid keyed on
   the distance to the nearest integer, and a uniform grid) **inside a fixed zone `[1,128)`**,
   while the same class field also carries BODY and NaN. The two ring classes are used 80 % / 19 %
   on uniform in-zone data and 99.8 % hull on near-integer data — measured, not asserted.
2. **Dyadic closedness with an exact total decode**: every one of the 2^32 codes decodes to one
   value, all of them are integer multiples of `2^-148`, so exact accumulation works for *every*
   code including the fine hull ones. (This is what the inherited bug F-A16 broke.)
3. **An exact total order without float**: `sort_key = (bucket, +-|v|·2^148)` orders all 2^32
   codes correctly, including 17,498 adjacent pairs that binary64 cannot separate.

## What is explicitly *not* claimed

* Not the first adaptive or tapered format.
* Not better than binary32 in general: relative error is 4× worse outside `[8,128)`.
* Not a state-of-the-art compressor or quantizer: those modules are absent.
* Not a neural-network format: measured 7-27× worse than binary32 on matmul/MLP.

No exhaustive prior-art search has been done. Until one is, this file describes the design and
its measured properties; it does not claim novelty.
