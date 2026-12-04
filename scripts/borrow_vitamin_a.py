#!/usr/bin/env python3
"""Isi vitamin_a_mcg (RAE) pada nutrition_repository_imputed.csv.

Latar belakang
--------------
`vitamin_a_mcg` 100% kosong pada TKPI maupun MyFCD, sehingga Tahap 2
merutekannya ke strategi "Pinjam USDA (kosong di kedua basis)", tetapi Tahap 1
tidak pernah meminjamnya dan Tahap 3 melaporkannya sebagai *unresolved*.
Skrip ini dijalankan setelah run_integration.py dan mengisi celah tersebut.

Urutan sumber nilai (yang pertama tersedia dipakai)
---------------------------------------------------
1. derived_measured        RAE = retinol + beta-karoten/12 (IOM 2001), keduanya
                           nilai terukur pangan itu sendiri.
2. derived_partly_imputed  Rumus yang sama; salah satu komponen terukur, yang lain
                           diambil dari hasil imputasi Tahap 3.
3. USDA_identical          Tidak ada komponen terukur; pinjam "Vitamin A, RAE"
                           (nutrient_id 1106) dari pangan USDA tertaut yang oleh
                           kedua ahli gizi dinilai identik.
4. USDA_similar            Sama, tautan dinilai mirip dengan perbedaan hanya
                           jenis/varietas/spesies (data_processed/
                           expert_validation_pairs.csv; aturan di
                           src/integration/expert_validation.py). Tautan lain
                           (mirip karena olah/bentuk/resep, berbeda) tidak dipakai.
                           Nilai pinjaman (3 dan 4) disetarakan kadar airnya
                           sesuai Pedoman TKPI (Kemenkes RI 2017, bagian 2.3):
                           bila selisih kadar air relatif > 10%, dihitung atas
                           dasar berat kering (src/imputation/borrowing.py).
5. derived_imputed         Rumus RAE dari retinol dan beta-karoten hasil imputasi.

Data terukur pangan lokal didahulukan karena tautan USDA menunjuk ke pangan
lain: pada data ini, untuk tautan MEDIUM, nilai USDA dan RAE turunan berbeda
lebih dari 2x pada sekitar separuh pasangan. Rumus RAE sendiri hampir eksak
pada data USDA (Spearman 0,991; median |galat| 0,0 mcg; n = 5.245).

carotene_total_mcg sengaja tidak dipakai, untuk menghindari penghitungan ganda
dengan beta-karoten.

Keluaran
--------
- nutrition_repository_imputed.csv: kolom vitamin_a_mcg diisi;
  missing_nutrient_count dan completeness_score dihitung ulang.
- vitamin_a_provenance.csv: asal nilai per pangan (sumber, tautan USDA, skor).
- reports/vitamin_a_review.md: ringkasan dan daftar pangan yang nilai turunannya
  sangat berbeda dari pangan USDA yang dinilai identik oleh ahli (tinjau manual).

Cara pakai
----------
    python scripts/borrow_vitamin_a.py            # tulis keluaran
    python scripts/borrow_vitamin_a.py --dry-run  # pratinjau saja
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.cleaning.normalizers import compute_completeness_score, compute_missing_nutrient_count
from src.imputation.borrowing import moisture_adjustment
from src.integration.expert_validation import SOURCE_LABEL, validated_links

ROOT = Path(__file__).resolve().parents[1]
USDA_DIR = ROOT / "usda-csv"
PROCESSED = ROOT / "data_processed"
REPOSITORY_PATH = PROCESSED / "nutrition_repository_imputed.csv"
PROVENANCE_PATH = PROCESSED / "vitamin_a_provenance.csv"
REVIEW_PATH = ROOT / "reports" / "vitamin_a_review.md"

VITAMIN_A_RAE_NUTRIENT_ID = 1106  # "Vitamin A, RAE", satuan UG (mikrogram)
WATER_NUTRIENT_ID = 1051
TARGET_COLUMN = "vitamin_a_mcg"
SOURCE_COLUMN = f"{TARGET_COLUMN}_source"
# Beda nilai turunan vs USDA identik yang dianggap perlu ditinjau.
REVIEW_RATIO = 10.0
REVIEW_MIN_DIFF_MCG = 100.0

SOURCES = {
    "TKPI": {"enriched": PROCESSED / "tkpi_enriched.csv", "links": PROCESSED / "tkpi_usda_links.csv", "sheet": "TKPI-USDA"},
    "MyFCD": {"enriched": PROCESSED / "myfcd_enriched.csv", "links": PROCESSED / "myfcd_usda_links.csv", "sheet": "MyFCD-USDA"},
}


def load_usda_vitamin_a() -> pd.DataFrame:
    """Vitamin A, RAE and water per fdc_id (columns usda_rae, usda_water)."""
    food_nutrient = pd.read_csv(
        USDA_DIR / "food_nutrient.csv",
        usecols=["fdc_id", "nutrient_id", "amount"],
        low_memory=False,
    )
    rows = food_nutrient[food_nutrient["nutrient_id"].isin([VITAMIN_A_RAE_NUTRIENT_ID, WATER_NUTRIENT_ID])]
    wide = rows.pivot_table(index="fdc_id", columns="nutrient_id", values="amount", aggfunc="first")
    return wide.rename(columns={VITAMIN_A_RAE_NUTRIENT_ID: "usda_rae", WATER_NUTRIENT_ID: "usda_water"})


def rae(retinol: float, beta_carotene: float) -> float:
    return round(retinol + beta_carotene / 12.0, 4)


def resolve_source(config: dict, usda: pd.DataFrame, imputed: pd.DataFrame) -> pd.DataFrame:
    measured = pd.read_csv(config["enriched"], usecols=["food_id", "retinol_mcg", "beta_carotene_mcg"])
    links = validated_links(pd.read_csv(config["links"]), config["sheet"])
    links["usda_rae"] = links["usda_fdc_id"].map(usda["usda_rae"])
    links["usda_water"] = links["usda_fdc_id"].map(usda["usda_water"])
    links = (
        links[links["usda_rae"].notna()]
        .sort_values("similarity_score", ascending=False)
        .drop_duplicates("source_food_id")
        .set_index("source_food_id")
    )

    records = []
    for row in measured.itertuples(index=False):
        food_id = row.food_id
        retinol, beta = row.retinol_mcg, row.beta_carotene_mcg
        link = links.loc[food_id] if food_id in links.index else None
        record = {
            "food_id": food_id,
            "usda_fdc_id": None if link is None else int(link["usda_fdc_id"]),
            "usda_food_name": None if link is None else link["usda_food_name"],
            "similarity_score": None if link is None else float(link["similarity_score"]),
            "confidence": None if link is None else link["confidence"],
            "expert_class": None if link is None else link["expert_class"],
            "usda_rae": None if link is None else float(link["usda_rae"]),
            "water_diff_pct": None,
            "moisture_factor": None,
            "moisture_rule": None,
        }

        imputed_retinol = imputed.at[food_id, "retinol_mcg"] if food_id in imputed.index else float("nan")
        imputed_beta = imputed.at[food_id, "beta_carotene_mcg"] if food_id in imputed.index else float("nan")

        if pd.notna(retinol) and pd.notna(beta):
            value, source = rae(retinol, beta), "derived_measured"
        elif (pd.notna(retinol) or pd.notna(beta)) and pd.notna(imputed_retinol) and pd.notna(imputed_beta):
            value = rae(retinol if pd.notna(retinol) else imputed_retinol, beta if pd.notna(beta) else imputed_beta)
            source = "derived_partly_imputed"
        elif link is not None:
            water = imputed.at[food_id, "water_g"] if food_id in imputed.index else float("nan")
            factor, diff, rule = moisture_adjustment(float(water), float(link["usda_water"]))
            value, source = round(float(link["usda_rae"]) * factor, 4), SOURCE_LABEL[link["borrow_rule"]]
            record.update({"water_diff_pct": None if pd.isna(diff) else round(diff, 2), "moisture_factor": round(factor, 4), "moisture_rule": rule})
        elif pd.notna(imputed_retinol) and pd.notna(imputed_beta):
            value, source = rae(imputed_retinol, imputed_beta), "derived_imputed"
        else:
            value, source = None, "unresolved"

        record[TARGET_COLUMN] = value
        record[SOURCE_COLUMN] = source
        records.append(record)
    return pd.DataFrame(records)


def needs_review(row: pd.Series) -> bool:
    if row["expert_class"] != "identik" or not str(row[SOURCE_COLUMN]).startswith("derived"):
        return False
    derived, usda = row[TARGET_COLUMN], row["usda_rae"]
    if pd.isna(derived) or pd.isna(usda) or abs(derived - usda) < REVIEW_MIN_DIFF_MCG:
        return False
    low, high = sorted([derived, usda])
    return high > REVIEW_RATIO * max(low, 1.0)


def write_review(provenance: pd.DataFrame, repository: pd.DataFrame) -> None:
    names = repository.set_index("food_id")["food_name_original"]
    lines = ["# Vitamin A (RAE) Review", "", "## Sumber nilai", "", "| Sumber | TKPI | MyFCD |", "|---|---|---|"]
    counts = provenance.groupby(["source", SOURCE_COLUMN]).size().unstack(0, fill_value=0)
    for source_label, row in counts.iterrows():
        lines.append(f"| {source_label} | {row.get('TKPI', 0)} | {row.get('MyFCD', 0)} |")

    flagged = provenance[provenance.apply(needs_review, axis=1)]
    lines += ["", "## Perlu tinjau manual", ""]
    if flagged.empty:
        lines.append("- Tidak ada.")
    else:
        lines.append(
            f"RAE turunan berbeda lebih dari {REVIEW_RATIO:g}x (dan lebih dari {REVIEW_MIN_DIFF_MCG:g} mcg) "
            "dari pangan USDA yang dinilai identik oleh ahli gizi. Nilai turunan tetap dipakai."
        )
        lines.append("")
        for row in flagged.itertuples(index=False):
            lines.append(
                f"- {row.food_id} ({names.get(row.food_id, '')}): turunan {getattr(row, TARGET_COLUMN):g} mcg, "
                f"USDA {row.usda_rae:g} mcg ({row.usda_food_name})"
            )
    REVIEW_PATH.parent.mkdir(parents=True, exist_ok=True)
    REVIEW_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--dry-run", action="store_true", help="tampilkan ringkasan tanpa menulis berkas")
    args = parser.parse_args()

    usda = load_usda_vitamin_a()
    repository = pd.read_csv(REPOSITORY_PATH)
    imputed = repository.set_index("food_id")[["retinol_mcg", "beta_carotene_mcg", "water_g"]]

    frames = []
    for source_name, config in SOURCES.items():
        frame = resolve_source(config, usda, imputed)
        frame.insert(1, "source", source_name)
        frames.append(frame)
        print(f"[VITAMIN_A] {source_name}: {frame[SOURCE_COLUMN].value_counts().to_dict()}")
    provenance = pd.concat(frames, ignore_index=True)

    values = provenance.set_index("food_id")[TARGET_COLUMN]
    repository[TARGET_COLUMN] = repository["food_id"].map(values)
    records = repository.to_dict("records")
    repository["missing_nutrient_count"] = [compute_missing_nutrient_count(r) for r in records]
    repository["completeness_score"] = [compute_completeness_score(r) for r in records]

    filled = repository[TARGET_COLUMN].notna()
    flagged = int(provenance.apply(needs_review, axis=1).sum())
    print(f"[VITAMIN_A] vitamin_a_mcg terisi {int(filled.sum())}/{len(repository)} baris, {flagged} perlu tinjau manual")
    if args.dry_run:
        return 0

    repository.to_csv(REPOSITORY_PATH, index=False, encoding="utf-8")
    provenance.to_csv(PROVENANCE_PATH, index=False, encoding="utf-8")
    write_review(provenance, repository)
    print(f"[VITAMIN_A] wrote {REPOSITORY_PATH.name}, {PROVENANCE_PATH.name}, {REVIEW_PATH.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
