# Validasi Ahli Gizi atas Pasangan Pangan (Entity Resolution)

Dua ahli gizi (penilai A, B) menilai secara terpisah 247 pasangan hasil pencocokan TF-IDF dengan kelas FAO/INFOODS (2012): identik, mirip, berbeda, tidak dapat dinilai. Kelas konsensus = kelas paling konservatif di antara kedua penilai.

## Kesepakatan antar penilai

| Lembar | Pasangan | Setuju | % setuju | Cohen's κ |
|---|---|---|---|---|
| TKPI-MyFCD | 62 | 61 | 98.4 | 0.966 |
| TKPI-USDA | 136 | 135 | 99.3 | 0.986 |
| MyFCD-USDA | 49 | 49 | 100.0 | 1.000 |
| Semua | 247 | 245 | 99.2 | 0.986 |

## Sebaran kelas

| Lembar | Kelas | Penilai A | Penilai B | Konsensus |
|---|---|---|---|---|
| TKPI-MyFCD | identik | 5 | 6 | 5 |
| TKPI-MyFCD | mirip | 13 | 12 | 13 |
| TKPI-MyFCD | berbeda | 43 | 43 | 43 |
| TKPI-MyFCD | tidak dapat dinilai | 1 | 1 | 1 |
| TKPI-USDA | identik | 6 | 7 | 6 |
| TKPI-USDA | mirip | 78 | 77 | 78 |
| TKPI-USDA | berbeda | 52 | 52 | 52 |
| TKPI-USDA | tidak dapat dinilai | 0 | 0 | 0 |
| MyFCD-USDA | identik | 15 | 15 | 15 |
| MyFCD-USDA | mirip | 10 | 10 | 10 |
| MyFCD-USDA | berbeda | 23 | 23 | 23 |
| MyFCD-USDA | tidak dapat dinilai | 1 | 1 | 1 |

## Pasangan yang dinilai berbeda

| ID | Pangan 1 | Pangan 2 | Penilai A | Penilai B | Konsensus |
|---|---|---|---|---|---|
| TM-047 | Minyak ikan (Fish, oil) | FISH OIL, COD LIVER OIL (MINYAK IKAN KOD) | mirip | identik | mirip |
| TU-092 | Minyak hiu, hati (shark, fish, liver, oil) | Fish oil, cod liver | mirip | identik | mirip |

Rerata keyakinan (skala 1–5; sel kosong tidak dihitung): penilai A 4.71 (kosong 1), penilai B 4.74 (kosong 12)

## Presisi pencocokan otomatis (TF-IDF) terhadap konsensus ahli

Presisi = proporsi pasangan yang dinilai identik oleh kedua ahli.

| Lembar | Label TF-IDF | Pasangan | identik | mirip | berbeda | tidak dapat dinilai | Presisi (identik) |
|---|---|---|---|---|---|---|---|
| TKPI-MyFCD | (tanpa label) | 10 | 0 | 4 | 6 | 0 | 0.0% |
| TKPI-MyFCD | HIGH | 5 | 3 | 2 | 0 | 0 | 60.0% |
| TKPI-MyFCD | LOW | 30 | 0 | 3 | 26 | 1 | 0.0% |
| TKPI-MyFCD | MEDIUM | 17 | 2 | 4 | 11 | 0 | 11.8% |
| TKPI-MyFCD | Semua | 62 | 5 | 13 | 43 | 1 | 8.1% |
| TKPI-USDA | HIGH | 18 | 2 | 10 | 6 | 0 | 11.1% |
| TKPI-USDA | MEDIUM | 118 | 4 | 68 | 46 | 0 | 3.4% |
| TKPI-USDA | Semua | 136 | 6 | 78 | 52 | 0 | 4.4% |
| MyFCD-USDA | HIGH | 17 | 9 | 4 | 3 | 1 | 52.9% |
| MyFCD-USDA | MEDIUM | 32 | 6 | 6 | 20 | 0 | 18.8% |
| MyFCD-USDA | Semua | 49 | 15 | 10 | 23 | 1 | 30.6% |

## Dampak pada peleburan TKPI-MyFCD

- Dilebur sebelum validasi (label tim): 8
- Dilebur setelah validasi (konsensus identik): 5
- Tetap dilebur: 5
- Tidak lagi dilebur (kembali menjadi baris terpisah): 3
  - tkpi_0191 Bubur sagu + myfcd_0193 DESSERT, SAGO PORRIDGE (BUBUR SAGU) (konsensus: mirip)
  - tkpi_0833 Rendang sapi, masakan + myfcd_0215 BEEF RENDANG (RENDANG DAGING LEMBU) (konsensus: mirip)
  - tkpi_1088 Mentega (Margarine) + myfcd_0114 SOFT MARGARINE (MARJERIN LEMBUT) (konsensus: mirip)
- Baru dilebur: 0

## Dampak pada peminjaman nilai USDA

Aturan: identik dipinjam (`USDA_identical`); mirip yang perbedaannya hanya jenis/varietas/spesies dipinjam dengan penyetaraan kadar air (`USDA_similar`); mirip karena cara olah/bentuk/resep, berbeda, dan tidak dapat dinilai tidak dipinjam (nilai dari model). Aturan ketat (hanya identik) dilaporkan sebagai sensitivitas di reports/usda_nutrients_review.md.

| Lembar | Pasangan | Dipinjam: identik | Dipinjam: mirip varietas | Tidak dipinjam |
|---|---|---|---|---|
| TKPI-USDA | 136 | 6 | 76 | 54 |
| MyFCD-USDA | 49 | 15 | 8 | 26 |
