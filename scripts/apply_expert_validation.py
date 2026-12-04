#!/usr/bin/env python3
"""Terapkan validasi ahli gizi atas pasangan pangan hasil entity resolution.

Masukan : data_raw/expert_validation/penilai_*.xlsx (satu berkas per penilai)
Keluaran:
- data_processed/expert_validation_pairs.csv   semua pasangan, kelas tiap penilai,
                                               kelas konsensus, aturan peminjaman
- data_processed/tkpi_myfcd_links_curated.csv  match_level = kelas konsensus
                                               (label tim sebelumnya disimpan di
                                               match_level_team)
- reports/expert_validation_report.md          kesepakatan antar penilai (Cohen's
                                               kappa), presisi pencocokan TF-IDF,
                                               perubahan peleburan dan peminjaman

Dijalankan sebelum borrow_vitamin_a.py, fill_usda_nutrients.py dan
integrate_databases.py. Aturan konsensus dan peminjaman: lihat
src/integration/expert_validation.py.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from config.imputation_settings import TKPI_MYFCD_LINKS_CURATED_PATH
from src.integration.expert_validation import (
    BORROW_IDENTICAL,
    BORROW_SIMILAR,
    CLASSES,
    PAIRS_PATH,
    SHEETS,
    cohen_kappa,
    load_forms,
)

ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data_processed"
REPORT_PATH = ROOT / "reports" / "expert_validation_report.md"
USDA_LINKS = {"TKPI-USDA": PROCESSED / "tkpi_usda_links.csv", "MyFCD-USDA": PROCESSED / "myfcd_usda_links.csv"}


def update_curated(pairs: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Set match_level of every TKPI-MyFCD pair to the expert consensus. Returns (new, old)."""
    old = pd.read_csv(TKPI_MYFCD_LINKS_CURATED_PATH)
    form = pairs[pairs["sheet"] == "TKPI-MyFCD"].rename(
        columns={"left_id": "tkpi_food_id", "right_id": "myfcd_food_id",
                 "left_name": "tkpi_food_name", "right_name": "myfcd_food_name"}
    )
    team_col = "match_level_team" if "match_level_team" in old.columns else "match_level"
    base = old.drop(columns=[c for c in ["match_level", "expert_confidence"] if c in old.columns and c != team_col])
    base = base.rename(columns={team_col: "match_level_team"})
    new = form[["tkpi_food_id", "myfcd_food_id", "tkpi_food_name", "myfcd_food_name", "consensus_class", "confidence_mean"]].merge(
        base.drop(columns=["tkpi_food_name", "myfcd_food_name"]), on=["tkpi_food_id", "myfcd_food_id"], how="outer"
    )
    if new["consensus_class"].isna().any():
        missing = new[new["consensus_class"].isna()][["tkpi_food_id", "myfcd_food_id"]].values.tolist()
        raise ValueError(f"curated pairs without an expert rating: {missing}")
    # similarity score / confidence for pairs that were not in the curated list
    scores = pd.read_csv(PROCESSED / "tkpi_myfcd_links.csv").drop_duplicates(["tkpi_food_id", "myfcd_food_id"])
    mutual = pd.read_csv(PROCESSED / "tkpi_myfcd_links_mutual.csv")[["tkpi_food_id", "myfcd_food_id", "confidence"]]
    new = new.merge(scores, on=["tkpi_food_id", "myfcd_food_id"], how="left", suffixes=("", "_all"))
    new["similarity_score"] = new["similarity_score"].fillna(new.pop("similarity_score_all"))
    new = new.merge(mutual, on=["tkpi_food_id", "myfcd_food_id"], how="left", suffixes=("", "_mutual"))
    new["confidence"] = new["confidence"].fillna(new.pop("confidence_mutual"))
    new = new.rename(columns={"consensus_class": "match_level", "confidence_mean": "expert_confidence"})
    columns = ["tkpi_food_id", "myfcd_food_id", "tkpi_food_name", "myfcd_food_name", "similarity_score", "confidence",
               "match_level", "match_level_team", "expert_confidence", "note"]
    new = new[columns].sort_values("similarity_score", ascending=False).reset_index(drop=True)
    return new, old.assign(level=old[team_col])


def kappa_table(pairs: pd.DataFrame, raters: list[str]) -> list[str]:
    a, b = (f"class_{r}" for r in raters[:2])
    lines = ["| Lembar | Pasangan | Setuju | % setuju | Cohen's κ |", "|---|---|---|---|---|"]
    for sheet in list(SHEETS) + ["Semua"]:
        part = pairs if sheet == "Semua" else pairs[pairs["sheet"] == sheet]
        agree = int((part[a] == part[b]).sum())
        lines.append(f"| {sheet} | {len(part)} | {agree} | {100 * agree / len(part):.1f} | {cohen_kappa(part[a], part[b]):.3f} |")
    return lines


def distribution_table(pairs: pd.DataFrame, raters: list[str]) -> list[str]:
    cols = [f"class_{r}" for r in raters] + ["consensus_class"]
    heads = [f"Penilai {r}" for r in raters] + ["Konsensus"]
    lines = ["| Lembar | Kelas | " + " | ".join(heads) + " |", "|---|---|" + "---|" * len(cols)]
    for sheet in SHEETS:
        part = pairs[pairs["sheet"] == sheet]
        for cls in CLASSES:
            lines.append(f"| {sheet} | {cls} | " + " | ".join(str(int((part[c] == cls).sum())) for c in cols) + " |")
    return lines


def tfidf_precision(pairs: pd.DataFrame) -> list[str]:
    lines = [
        "| Lembar | Label TF-IDF | Pasangan | identik | mirip | berbeda | tidak dapat dinilai | Presisi (identik) |",
        "|---|---|---|---|---|---|---|---|",
    ]
    curated = pd.read_csv(PROCESSED / "tkpi_myfcd_links_mutual.csv")
    frames = {
        "TKPI-MyFCD": pairs[pairs["sheet"] == "TKPI-MyFCD"].merge(
            curated.rename(columns={"tkpi_food_id": "left_id", "myfcd_food_id": "right_id"})[["left_id", "right_id", "confidence"]],
            on=["left_id", "right_id"], how="left"),
    }
    for sheet, path in USDA_LINKS.items():
        links = pd.read_csv(path)[["source_food_id", "usda_fdc_id", "confidence"]]
        links = links.assign(left_id=links["source_food_id"], right_id=links["usda_fdc_id"].astype(str))
        part = pairs[pairs["sheet"] == sheet].assign(right_id=lambda d: d["right_id"].astype(float).astype(int).astype(str))
        frames[sheet] = part.merge(links[["left_id", "right_id", "confidence"]].drop_duplicates(["left_id", "right_id"]),
                                   on=["left_id", "right_id"], how="left")
    for sheet, part in frames.items():
        part = part.assign(confidence=part["confidence"].fillna("(tanpa label)"))
        for label, group in list(part.groupby("confidence")) + [("Semua", part)]:
            counts = group["consensus_class"].value_counts()
            lines.append(
                f"| {sheet} | {label} | {len(group)} | " + " | ".join(str(int(counts.get(c, 0))) for c in CLASSES)
                + f" | {100 * counts.get('identik', 0) / len(group):.1f}% |"
            )
    return lines


def write_report(pairs: pd.DataFrame, raters: list[str], new: pd.DataFrame, old: pd.DataFrame) -> None:
    class_cols = [f"class_{r}" for r in raters]
    lines = [
        "# Validasi Ahli Gizi atas Pasangan Pangan (Entity Resolution)",
        "",
        f"Dua ahli gizi (penilai {', '.join(raters)}) menilai secara terpisah {len(pairs)} pasangan hasil pencocokan "
        "TF-IDF dengan kelas FAO/INFOODS (2012): identik, mirip, berbeda, tidak dapat dinilai. "
        "Kelas konsensus = kelas paling konservatif di antara kedua penilai.",
        "",
        "## Kesepakatan antar penilai",
        "",
        *kappa_table(pairs, raters),
        "",
        "## Sebaran kelas",
        "",
        *distribution_table(pairs, raters),
        "",
        "## Pasangan yang dinilai berbeda",
        "",
    ]
    disagree = pairs[~pairs["agree"]]
    if disagree.empty:
        lines.append("- Tidak ada.")
    else:
        lines += ["| ID | Pangan 1 | Pangan 2 | " + " | ".join(f"Penilai {r}" for r in raters) + " | Konsensus |",
                  "|---|---|---|" + "---|" * (len(raters) + 1)]
        for row in disagree.itertuples(index=False):
            classes = " | ".join(str(getattr(row, c)) for c in class_cols)
            lines.append(f"| {row.pair_id} | {row.left_name} | {row.right_name} | {classes} | {row.consensus_class} |")
    conf_cols = [f"confidence_{r}" for r in raters]
    lines += [
        "",
        "Rerata keyakinan (skala 1–5; sel kosong tidak dihitung): "
        + ", ".join(f"penilai {r} {pairs[c].mean():.2f} (kosong {int(pairs[c].isna().sum())})" for r, c in zip(raters, conf_cols)),
        "",
        "## Presisi pencocokan otomatis (TF-IDF) terhadap konsensus ahli",
        "",
        "Presisi = proporsi pasangan yang dinilai identik oleh kedua ahli.",
        "",
        *tfidf_precision(pairs),
        "",
        "## Dampak pada peleburan TKPI-MyFCD",
        "",
    ]
    old_identik = set(map(tuple, old[old["level"] == "identik"][["tkpi_food_id", "myfcd_food_id"]].values))
    new_identik = set(map(tuple, new[new["match_level"] == "identik"][["tkpi_food_id", "myfcd_food_id"]].values))
    names = new.set_index(["tkpi_food_id", "myfcd_food_id"])
    lines += [
        f"- Dilebur sebelum validasi (label tim): {len(old_identik)}",
        f"- Dilebur setelah validasi (konsensus identik): {len(new_identik)}",
        f"- Tetap dilebur: {len(old_identik & new_identik)}",
    ]
    for title, keys in [("Tidak lagi dilebur (kembali menjadi baris terpisah)", old_identik - new_identik),
                        ("Baru dilebur", new_identik - old_identik)]:
        lines.append(f"- {title}: {len(keys)}")
        for key in sorted(keys):
            row = names.loc[key]
            lines.append(f"  - {key[0]} {row.tkpi_food_name} + {key[1]} {row.myfcd_food_name} (konsensus: {row.match_level})")
    lines += [
        "",
        "## Dampak pada peminjaman nilai USDA",
        "",
        "Aturan: identik dipinjam (`USDA_identical`); mirip yang perbedaannya hanya jenis/varietas/spesies dipinjam "
        "dengan penyetaraan kadar air (`USDA_similar`); mirip karena cara olah/bentuk/resep, berbeda, dan tidak dapat "
        "dinilai tidak dipinjam (nilai dari model). Aturan ketat (hanya identik) dilaporkan sebagai sensitivitas di "
        "reports/usda_nutrients_review.md.",
        "",
        "| Lembar | Pasangan | Dipinjam: identik | Dipinjam: mirip varietas | Tidak dipinjam |",
        "|---|---|---|---|---|",
    ]
    for sheet in USDA_LINKS:
        part = pairs[pairs["sheet"] == sheet]["borrow_rule"].value_counts()
        n = int(part.sum())
        ident, sim = int(part.get(BORROW_IDENTICAL, 0)), int(part.get(BORROW_SIMILAR, 0))
        lines.append(f"| {sheet} | {n} | {ident} | {sim} | {n - ident - sim} |")
    REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    REPORT_PATH.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    pairs = load_forms()
    raters = [c.removeprefix("class_") for c in pairs.columns if c.startswith("class_")]
    pairs.to_csv(PAIRS_PATH, index=False, encoding="utf-8")
    new, old = update_curated(pairs)
    new.to_csv(TKPI_MYFCD_LINKS_CURATED_PATH, index=False, encoding="utf-8")
    write_report(pairs, raters, new, old)
    print(f"[EXPERT] {len(pairs)} pasangan, {int(pairs['agree'].sum())} sepakat; "
          f"identik untuk dilebur: {int((new['match_level'] == 'identik').sum())}")
    print(pairs.groupby(["sheet", "borrow_rule"]).size().to_string())
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
