# USDA-only Nutrients Review

Nilai magnesium, gula total, lemak jenuh, kolesterol, vitamin B6 dan B12 untuk TKPI dan MyFCD.

## Sumber nilai

| Nutrisi | Sumber | TKPI | MyFCD |
|---|---|---|---|
| cholesterol_mg | USDA_identical | 6 | 15 |
| cholesterol_mg | USDA_model | 1064 | 211 |
| cholesterol_mg | USDA_similar | 76 | 8 |
| magnesium_mg | USDA_identical | 6 | 15 |
| magnesium_mg | USDA_model | 1065 | 212 |
| magnesium_mg | USDA_similar | 75 | 7 |
| saturated_fat_g | USDA_identical | 6 | 15 |
| saturated_fat_g | USDA_model | 1067 | 211 |
| saturated_fat_g | USDA_similar | 73 | 8 |
| sugars_total_g | USDA_identical | 6 | 13 |
| sugars_total_g | USDA_model | 1088 | 213 |
| sugars_total_g | USDA_similar | 52 | 8 |
| vitamin_b12_mcg | USDA_identical | 6 | 15 |
| vitamin_b12_mcg | USDA_model | 1066 | 212 |
| vitamin_b12_mcg | USDA_similar | 74 | 7 |
| vitamin_b6_mg | USDA_identical | 6 | 15 |
| vitamin_b6_mg | USDA_model | 1068 | 212 |
| vitamin_b6_mg | USDA_similar | 72 | 7 |

## Akurasi model (5-fold CV pada USDA SR Legacy)

nRMSE = RMSE / sd nilai asli (1,0 setara menebak rerata). Akurasi ini berlaku untuk pangan USDA;
pada TKPI/MyFCD prediktornya berupa campuran nilai terukur dan hasil imputasi, sehingga galat sebenarnya bisa lebih besar.

| Nutrisi | n latih | R² | nRMSE | Spearman |
|---|---|---|---|---|
| magnesium_mg | 7421 | 0.817 | 0.428 | 0.916 |
| sugars_total_g | 6007 | 0.829 | 0.413 | 0.911 |
| saturated_fat_g | 7450 | 0.716 | 0.533 | 0.976 |
| cholesterol_mg | 7394 | 0.637 | 0.603 | 0.910 |
| vitamin_b6_mg | 7262 | 0.736 | 0.514 | 0.901 |
| vitamin_b12_mcg | 7113 | 0.682 | 0.564 | 0.891 |

## Sensitivitas: aturan ketat (hanya pasangan identik yang dipinjam)

Dengan aturan ketat, sel `USDA_similar` diganti prediksi model (`USDA_model`). Tabel membandingkan nilai pinjaman mirip-varietas dengan prediksi model untuk sel yang sama. Rasio = pinjaman / model.

| Nutrisi | Sel USDA_similar | Median |selisih| | Median rasio | Sel dengan rasio < 0,5 atau > 2 | Spearman |
|---|---|---|---|---|---|
| cholesterol_mg | 84 | 1.14 | 0.00 | 60 | 0.77 |
| magnesium_mg | 82 | 12.5 | 0.85 | 27 | 0.65 |
| saturated_fat_g | 81 | 0.122 | 0.90 | 33 | 0.86 |
| sugars_total_g | 60 | 1.24 | 0.42 | 35 | 0.70 |
| vitamin_b12_mcg | 81 | 0.0884 | 0.00 | 65 | 0.68 |
| vitamin_b6_mg | 79 | 0.0831 | 0.87 | 39 | 0.55 |

Porsi sel: aturan bertingkat (dipakai) 7.1% dipinjam, 92.9% model; aturan ketat 1.5% dipinjam, 98.5% model.

## Penyetaraan kadar air nilai pinjaman (Pedoman TKPI, Kemenkes RI 2017)

Bila |air pangan - air USDA| / air USDA > 10%, nilai USDA dikali (100 - air pangan) / (100 - air USDA) (dasar berat kering); bila tidak, dipinjam langsung.

| Sumber | Pangan tertaut | Langsung | Berat kering | Tanpa data air | Median faktor (berat kering) | Rentang faktor |
|---|---|---|---|---|---|---|
| MyFCD | 23 | 8 | 15 | 0 | 0.98 | 0.39–2.05 |
| TKPI | 82 | 60 | 22 | 0 | 0.96 | 0.41–1.98 |

### Faktor ekstrem (< 0.5 atau > 2): tinjau tautannya

Faktor sebesar ini biasanya berarti bentuk pangan berbeda (segar vs kering, mentah vs matang) atau tautan yang keliru. Penyetaraan berat kering mengoreksi perbedaan bentuk, tetapi tidak memperbaiki tautan yang salah pangan.

- myfcd_0104 -> Fish oil, cod liver (USDA 173577): faktor 0.39, selisih air inf%
- tkpi_0486 -> Winged bean leaves, raw (USDA 170478): faktor 0.41, selisih air 18%
- tkpi_0140 -> Yam, raw (USDA 170071): faktor 0.49, selisih air 22%
- myfcd_0099 -> Yogurt, vanilla, low fat. (USDA 170888): faktor 2.05, selisih air 28%
