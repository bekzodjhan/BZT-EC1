# Security and robustness

The decoder is the attack surface: it eats 32-bit integers from files and networks. This file
states what is enforced, what was fuzzed, and what the worst failure mode is.

## 1. Decoder totality

Every one of the 2^32 codes decodes to exactly one value for every 32-bit format here. There is
no "invalid code" that can crash or silently reinterpret memory: `decode` is total by
construction (`docs/PROOFS.md` P1).

* `tests/test_exhaustive_sample.py` decodes 200,000 random codes per format.
* `tests/test_fuzz.py` decodes 5,000 random 4-byte sequences per format.
* Out-of-range integers (`-1`, `2^32`, `2^40`) raise `InvalidCode` — they are *not* masked.

## 2. What was fuzzed, and with what

| target | input | iterations | result |
|---|---|---|---|
| `decode` (5 formats) | random 32-bit codes | 25,000 | no exception, no crash |
| `encode` (5 formats) | random rationals, exponents ±40 | 10,000 | only documented `EncodeError` for domain refusals |
| `to_fraction` | malformed strings (`""`, `"abc"`, `"1/0"`, `"NaN"`, `"--1"`) | 8 cases | `UnsupportedValue`, never a silent zero |
| `to_fraction` | non-finite floats | 3 cases | `UnsupportedValue` (a NaN is not silently a number) |
| Gorilla decoder | encoded bitstreams | round-trip on 500 random + 200 real codes | lossless |

Not done: coverage-guided fuzzing (AFL/libFuzzer), and no fuzzing of the *C* decoder beyond the
parity test. That is a gap, listed in `KNOWN_LIMITATIONS.md`.

## 3. Resource limits

| resource | limit | enforcement |
|---|---|---|
| code space | 32 bits | `InvalidCode` outside `[0, 2^32-1]` |
| exact accumulator bins | one per distinct exponent (≤ ~50) | `ExactSum` grows only with distinct `k` |
| `ExactSum` values | unbounded integers | Python integers; a hostile stream of `2^-k` values grows memory linearly in distinct `k` |
| Gorilla bitstream | one `int` per bit in the reference encoder | the reference is for measurement, not for untrusted input; a production decoder must stream |
| selector sample | 1,000 values | `choose()` truncates |

**Known exposure:** `compression.gorilla.decode_bits` indexes `bits[i]` without a length check. A
truncated bitstream raises `IndexError` rather than a typed error. It is a reference
implementation, not a parser for untrusted input — but that is a real limitation, not a
theoretical one.

## 4. Silent corruption — the case study

The worst defect class is a wrong answer with no error. This project has one documented case from
its source repository:

* **F-A16** — exact accumulation read IEEE binary32 fields out of an A21H code, so
  `0x004B0001 × 1.0` returned `6.89e-39` instead of `1.00000024`. No exception, no warning.
* **Fix** — every exact operation asks the format for `dyadic(code)`; the bug cannot recur
  without failing `tests/test_regression_fa16.py`.
* **Lesson recorded** — a decoder that returns a plausible wrong value is worse than one that
  raises. The current design returns `Fraction` or a *string* special, never a float, so a caller
  cannot accidentally treat `nan` as a number.

## 5. Integrity and versioning

* Every experiment record pins `git_commit` and the dataset SHA-256 (`dataset_checksum`), so a
  number can be traced to the exact code and inputs.
* `Format.info.version` and the package version are independent; a change that alters any code's
  meaning requires a major bump and a migration note (`MASTER_ARCHITECTURE.md`).
* Lossy codecs expose their error: `bfp.quantize_block` returns the quantized values and the bit
  cost, and every lossy row in `results/compression.csv` carries `max_abs_error`.

## 6. What a caller must do

1. Validate the format version before decoding stored data (`Format.describe()["version"]`).
2. Treat `"nan"`, `"inf"`, `"-inf"` as first-class results, not as errors.
3. Check `EncodeError` for fixed-point formats: a value outside the domain is refused, never
   wrapped.
4. Do not feed an untrusted bitstream to the reference Gorilla decoder; wrap it and bound the
   length first.
5. Do not use a lossy path in a safety-critical decision without validating the downstream task.

## 7. Dependency surface

The Python path has **no third-party runtime dependencies** (standard library only), which removes
the usual supply-chain surface. `pytest` is required for the test suite; `numpy` is optional and
only used inside two `quantize()` helpers in the ported engine (lazy import).
