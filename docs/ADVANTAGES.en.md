# BZT-EC1 — Measured advantages — and where they do not hold

> Adaptive 32-bit formats, exact accumulation, honest benchmarks

Author: **Bekzodjhan** · 1 January 2027 · version 1.0

## Every direction, one row at a time

Every number below was produced by a command that is in this file, on the datasets named in the source column. Nothing here is copied from a claim without a file behind it. A row marked **loss** is a direction where the baseline is better; those rows stay in the table because a report that lists only the wins cannot be used to make a decision.

| Direction | Ours | Baseline | Ratio | Verdict | Source |
|---|---|---|---|---|---|
| Aniqlik, `[1,128)` zonasi / Accuracy in `[1,128)` | `1.189e-07` | `3.812e-06 (p24)` | 32.05x | **win** | `results/accuracy.csv`, `synthetic_uniform_pm128` |
| Aniqlik, bozor sentlari / Accuracy, market cents | `1.190e-07` | `3.801e-06 (p24)` | 31.96x | **win** | `results/accuracy.csv`, `market_cents` |
| Aniqlik, butunga yaqin / Accuracy, near integer | `1.479e-08` | `3.809e-06 (p24)` | 257.56x | **win** | `results/accuracy.csv`, `near_integer` |
| O'rtacha xato, sentlar / Mean error, cents | `6.065e-08` | `1.306e-06 (p24)` | 21.53x | **win** | `results/accuracy.csv`, `market_cents` |
| Aniqlik, `[-1,1)` / Accuracy on `[-1,1)` | `1.190e-07` | `2.963e-08 (p24)` | 0.25x | **loss** | `results/accuracy.csv`, `synthetic_uniform_pm1` |
| Aniqlik, N(0,1) / Accuracy on N(0,1) | `1.178e-07` | `1.063e-07 (p24)` | 0.90x | **loss** | `results/accuracy.csv`, `synthetic_normal` |
| Aniq yig'indi / Exact accumulation | `1.562e-07` | `1.155e-06 (naive)` | 7.4x | **win** | `results/exact_accum_parity.txt`, n=64, 200 trials |
| Yo'qotishsiz aylanish / Lossless round-trip | `0` | `0` | tie | **tie** | `results/exhaustive.csv`, all 2^32 codes |
| Mustaqil kodlash mosligi / Independent encode agreement | `1.000000` | `-` | - | **win** | `results/independent_encode.csv` |
| Siqish, sentlar / Compression, cents | `31.24 b/pv` | `26.48 b/pv (p24)` | 0.85x | **loss** | `results/compression.csv`, codec `split` |
| Kodlash tezligi (C) / Encode speed, C | `45.2 ns` | `0.894 ns (float32 hw)` | 0.02x | **loss** | `results/native_bench.csv`; `results/speed_fair.csv` |

### How to read the ratio

For an error ratio, `ratio = baseline_error / our_error`, so `> 1` means we are more accurate. For a cost or size ratio, `ratio = baseline_cost / our_cost`, so `> 1` means we are cheaper; a compression row therefore reads `26.48 / 31.24 = 0.85`, i.e. we use **more** bits and lose. The direction is stated in every row so the ratio cannot be read backwards.

## The formulas, stated so you can recompute by hand

```
max_abs      = max_i |decode(encode(x_i)) - x_i|
mean_abs     = (1/n) * sum_i |decode(encode(x_i)) - x_i|
rel_err      = |x_hat - x| / |x|
agree_rate   = agree / (agree + differ)
bits_per_value = total_bits / n_values
ns_per_op    = elapsed_nanoseconds / n_operations
ratio        = baseline_metric / our_metric     (direction stated per row)
```

`n = 400` values unless the source column says otherwise. The 400 values are drawn log-uniformly
from the stated domain, and every codec sees the same 400 values in the same order.


## Reproduce

```bash
python3 tools/verify/measure.py BZT-EC1 a21h14
python3 -m pytest tests
```

