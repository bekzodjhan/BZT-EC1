# BZT-EC1 (o‘zbekcha)

Tekshirilgan sonli ekotizim: bitta interfeys, bitta registr, bitta selektor, bitta benchmark
protokoli, bitta audit izi — va `results/` dagi raqam hamda `experiments/` dagi yozuv bilan
tasdiqlanmagan hech qanday da’vo yo‘q.

**Tadqiqot ko‘rinishi (v0.21.0).** Ishlab chiqarishga tayyor emas; sabablari
`docs/RELEASE_CHECKLIST.md` da sanab o‘tilgan.

Asosiy format — **BZT-A21H v1.4**: 32 bitli adaptiv format bo‘lib, ikki class bitini qiymatning
butun qismini `[1,128)` oralig‘ida aniq saqlashga sarflaydi. Shu zonada uning mutlaq xatosi IEEE
binary32 dan 32 baravar, butun songa yaqin joyda 257 baravar kichik; binary32 400 qiymatdan
197 tasida buzadigan `2^-20` mutlaq chegarani u hech qachon buzmaydi; native encoder 39.5 ns da
ishlaydi (median, IQR 1.3, n=30; `docs/BENCHMARK_PROTOCOL.md` §8). Zonadan tashqarida esa nisbiy
xatolik binary32 dan 4 baravar yomon — va buni har bir jadval ochiq aytadi.

## O'lchangan ustunliklar

Bu repozitoriya da'vo qiladigan har bir ustunlik o'lchangan — formula va manba fayli bilan
[`docs/ADVANTAGES.uz.md`](docs/ADVANTAGES.uz.md) da ([english](docs/ADVANTAGES.en.md)). U faylda
biz **yutadigan** yo'nalishlar, baza yutadigan yo'nalishlar va har bir nisbatni qanday o'qish
kerakligi yozilgan.

Binary32 (`p24`) ga nisbatan asosiy raqamlar:

| yo'nalish | bizniki | baza | nisbat | xulosa |
|---|---|---|---|---|
| maks. abs xato, `[1,128)` | `1.189e-07` | `3.812e-06` | **32.05x** | yutuq |
| maks. abs xato, butunga yaqin | `1.479e-08` | `3.809e-06` | **257.56x** | yutuq |
| maks. abs xato, `[-1,1)` | `1.190e-07` | `2.963e-08` | 0.25x | **4x yutqazamiz** |
| aniq yig'indi | `1.562e-07` | `1.155e-06` | **7.4x** | yutuq |
| kodlash tezligi, C | `45.2 ns` | `0.894 ns` | 0.02x | **50x yutqazamiz** |

Yutqazish qatorlari ataylab jadvalda: faqat yutuqlarni sanaydigan hisobot bilan qaror qabul qilib
bo'lmaydi. Ustunlik `[1,128)` va pul o'lchamidagi qiymatlarda haqiqiy, va uning narxi — kodlash
vaqti.

## Holat

| dvigatel | element | holat | dalil |
|---|---|---|---|
| tasvirlash | `a21h14` (BZT-A21H v1.4) | **QABUL** | `results/accuracy.csv`, 257 test |
| tasvirlash | `a21h14_n9` | EKSPERIMENTAL | registrga kiritilgan, test qilingan, benchmark qilinmagan |
| tasvirlash | `p24`, `q1616`, `posit32` | baseline | aniq implementatsiyalar |
| tasvirlash | native C yo‘l (`csrc/`) | **QABUL** | 40 000 holatli bit-parity test, 38.8 ns encode |
| tasvirlash | zona kengligi variantlari `a21h_n5..n9` | EKSPERIMENTAL | faqat ablatsiya (`results/zone_width.csv`) |
| tasvirlash | bir class-bit variantlari `a21h1h`, `a21h1u` | EKSPERIMENTAL | faqat ablatsiya (`results/class_bits.csv`) |
| verifikatsiya | to‘liq 2^32 kodni kezish | **QABUL** | `results/exhaustive.csv`: 6 format, `value_lost = 0` |
| hisoblash | aniq summa / dot / yaxlitlangan add-mul | **QABUL** | har bir dyadic kod uchun aniq |
| siqish | Gorilla, BFP, zlib, field-split | baseline, o‘lchangan | `results/compression.csv` |
| siqish | **ZFP 1.0.1** (ixtiyoriy `zfpy`) | kuchli baseline, o‘lchangan | `results/compression.csv` |
| siqish | `bzt-p`, `bzt-2l` | **mavjud emas** | avval ZFP/SZ3 bilan taqqoslash kerak |
| AI aniqlik | int8/4, fp16, bf16, fp8, fp4 | baseline, o‘lchangan | `results/quant.csv` |
| AI aniqlik | `qdi`, `kv-cache` | **mavjud emas** | haqiqiy model va task metriki kerak |
| qaror | xavfsiz fallback bilan `selector` | **QABUL** | `bzt-ec1 select`, `tests/test_selector.py` |
| verifikatsiya | o‘zgarmas eksperiment yozuvlari | **QABUL** | `experiments/records/`, `bzt-ec1 experiment verify` |

## Bitta manba (v0.10.0)

Layout endi uch joyda qo'lda yozilmaydi:

| nima | qayerda |
|---|---|
| normativ spetsifikatsiya | `spec/a21h14.json` |
| generatsiya | `python3 tools/spec_gen.py` → `generated/a21h14_layout.{py,h}`, `spec/golden_vectors.csv` |
| tekshiruv | `python3 tools/spec_gen.py --check`, `python3 tools/layout_inventory.py` |
| audit | `reports/audit/ISSUE_REGISTER.md` (AUD-001..007) |

Generator dvigatelni o'qimaydi: konstantalar JSON'dan olinadi, dvigatel va C kutubxonasi bilan
mosligini **test** tekshiradi. Golden vektorlar ham spetsifikatsiyadan chiqadi (masalan 1.5 ikki
klassda aniq — tie qoidasi BODY'ni tanlaydi).

## Tez boshlash

```bash
git clone https://github.com/bekzodjhan/BZT-EC1.git && cd BZT-EC1
python3 -m pip install -e ".[test]"
make -C csrc libbzt.so                   # ixtiyoriy: native yo‘l

bzt-ec1 list-modules
bzt-ec1 self-test                        # formatlar + native parity
bzt-ec1 encode a21h14 1.0000001          # -> 0x0049AD7F
bzt-ec1 test --all                       # 257 test
bzt-ec1 benchmark --suite all            # results/*.csv + eksperiment yozuvlari
```

## Nima isbotlangan, nima faqat o‘lchangan

| da’vo | holat | dalil |
|---|---|---|
| `decode` butun kod fazosida aniqlangan | **isbotlangan** | `docs/PROOFS.md` P1, 2^32 kezish |
| `dyadic(code)` qiymatni aniq tiklaydi | **isbotlangan** | `docs/PROOFS.md` P2 |
| `ExactSum` aniq | **isbotlangan** | `docs/PROOFS.md` P3 |
| ring panjarada eng yaqin kod urug‘dan ±1 ichida | **isbotlangan** (qo‘lda tekshirilgan isbot + 8,4M Voronoi katagi) | `proofs/nearest_code.md` §5, `tests/test_proof_cases.py` |
| class chegaralarida kanonik kod tanlanadi | **tekshirilgan** | `benchmarks/tie_hunt.py`, 2 005 chok qiymati |
| Float32 dan aniqroq (zonada) | **o‘lchangan** | `results/accuracy.csv` |
| Posit32 dan tez/aniq | **o‘lchangan** | `results/speed.csv`, `results/accuracy.csv` |

## Cheklovlar (qisqa)

- Zonadan tashqarida nisbiy xatolik binary32 dan 4 baravar yomon.
- Encoder tezligi Python’da ~117 µs/qiymat; native C — 38.8 ns. Bu ikki raqamni bir-biriga
  tenglashtirmang.
- `bzt-p`, `bzt-2l`, QDI, KV-cache: bu repoda mavjud emas, da’vo qilinmaydi.
- GPU, energiya, real LLM: hech qachon o‘lchanmagan.
- Yangilik darajasi: A21H uchun **N2 (cheklangan yangi usul)** dan yuqori da’vo qilinmaydi
  (`docs/PRIOR_ART_REVIEW.md`, master reja §3 protokoli).

To‘liq ro‘yxat: `docs/KNOWN_LIMITATIONS.md`. Master reja bandlarining holati:
`docs/MASTER_PLAN_GAP.md`.

## Hujjatlar

| fayl | mazmun |
|---|---|
| `docs/FORMAT_SPEC.md` | bit-layout, kodlash/dekodlash formulalari, chegaralar |
| `proofs/nearest_code.md` | eng yaqin kod lemmasi (F-A20) |
| `docs/BENCHMARK_PROTOCOL.md` | o‘lchov qoidalari, 30 takrorli protokol |
| `docs/RESULTS_SUMMARY.md` | barcha o‘lchangan natijalar |
| `docs/CLAIMS_LEDGER.md` | har bir da’vo + bajariladigan buyruq |
| `docs/MASTER_PLAN_GAP.md` | master reja bandlari bo‘yicha holat |
| `docs/KNOWN_LIMITATIONS.md` | cheklovlar va qayta urinilmaydigan tajribalar |

Inglizcha asosiy hujjat: `README.md`.
