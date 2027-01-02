# BZT-EC1 — O'lchangan ustunliklar — va ular qayerda o'rinli emas

> Adaptive 32-bit formats, exact accumulation, honest benchmarks

Author: **Bekzodjhan** · 1 January 2027 · version 1.0

## Har bir yo'nalish, alohida qator

Quyidagi har bir raqam shu faylda keltirilgan buyruq bilan, manba ustunida ko'rsatilgan to'plamda olingan. Hech bir raqam ortida fayl turmagan da'vodan ko'chirilmagan. **loss** deb belgilangan qator — baza yaxshiroq bo'lgan yo'nalish; bunday qatorlar jadvalda qoladi, chunki faqat yutuqlarni sanaydigan hisobot bilan qaror qabul qilib bo'lmaydi.

| Yo'nalish | Bizniki | Baza | Nisbat | Xulosa | Manba |
|---|---|---|---|---|---|
| Aniqlik, `[1,128)` zonasi / Accuracy in `[1,128)` | `1.189e-07` | `3.812e-06 (p24)` | 32.05x | **yutuq** | `results/accuracy.csv`, `synthetic_uniform_pm128` |
| Aniqlik, bozor sentlari / Accuracy, market cents | `1.190e-07` | `3.801e-06 (p24)` | 31.96x | **yutuq** | `results/accuracy.csv`, `market_cents` |
| Aniqlik, butunga yaqin / Accuracy, near integer | `1.479e-08` | `3.809e-06 (p24)` | 257.56x | **yutuq** | `results/accuracy.csv`, `near_integer` |
| O'rtacha xato, sentlar / Mean error, cents | `6.065e-08` | `1.306e-06 (p24)` | 21.53x | **yutuq** | `results/accuracy.csv`, `market_cents` |
| Aniqlik, `[-1,1)` / Accuracy on `[-1,1)` | `1.190e-07` | `2.963e-08 (p24)` | 0.25x | **yutqazish** | `results/accuracy.csv`, `synthetic_uniform_pm1` |
| Aniqlik, N(0,1) / Accuracy on N(0,1) | `1.178e-07` | `1.063e-07 (p24)` | 0.90x | **yutqazish** | `results/accuracy.csv`, `synthetic_normal` |
| Aniq yig'indi / Exact accumulation | `1.562e-07` | `1.155e-06 (naive)` | 7.4x | **yutuq** | `results/exact_accum_parity.txt`, n=64, 200 trials |
| Yo'qotishsiz aylanish / Lossless round-trip | `0` | `0` | tie | **durang** | `results/exhaustive.csv`, all 2^32 codes |
| Mustaqil kodlash mosligi / Independent encode agreement | `1.000000` | `-` | - | **yutuq** | `results/independent_encode.csv` |
| Siqish, sentlar / Compression, cents | `31.24 b/pv` | `26.48 b/pv (p24)` | 0.85x | **yutqazish** | `results/compression.csv`, codec `split` |
| Kodlash tezligi (C) / Encode speed, C | `45.2 ns` | `0.894 ns (float32 hw)` | 0.02x | **yutqazish** | `results/native_bench.csv`; `results/speed_fair.csv` |

### Nisbatni qanday o'qish kerak

Xato nisbati uchun `nisbat = baza_xatosi / bizning_xato`, ya'ni `> 1` — biz aniqroq. Narx yoki hajm nisbati uchun `nisbat = baza_narxi / bizning_narx`, ya'ni `> 1` — biz arzonroq; shuning uchun siqish qatori `26.48 / 31.24 = 0.85` deb o'qiladi, ya'ni biz **ko'proq** bit sarflaymiz va yutqazamiz. Har bir qatorda yo'nalish yozilgan, shuning uchun nisbatni teskari o'qib bo'lmaydi.

## Formulalar — qo'lda qayta hisoblash uchun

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


## Qayta yugurish

```bash
python3 tools/verify/measure.py BZT-EC1 a21h14
python3 -m pytest tests
```

