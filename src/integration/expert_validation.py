"""Expert (nutritionist) validation of the entity-resolution food pairs.

Two nutritionists rated, independently, every automatically matched pair in
data_raw/expert_validation/penilai_*.xlsx (one workbook per rater, three
sheets: TKPI-MyFCD, TKPI-USDA, MyFCD-USDA). Classes follow the FAO/INFOODS
Guidelines for Food Matching (2012):

- identik               same food, part, form and preparation: values are interchangeable;
- mirip                 same kind of food differing in one aspect that can change composition;
- berbeda               different foods, similar names only;
- tidak dapat dinilai   description too general to decide.

Consensus of the two raters is the more conservative class (lowest rank),
so a pair is only used as identical when both raters call it identical.

What the consensus decides
--------------------------
- TKPI-MyFCD: only ``identik`` pairs are merged into one row
  (src.integration.database_merge).
- TKPI-USDA / MyFCD-USDA: which USDA values may be borrowed
  (scripts/borrow_vitamin_a.py, scripts/fill_usda_nutrients.py):

  * ``identical``        consensus identik -> borrowed, moisture-adjusted;
  * ``similar_variety``  consensus mirip and every rater who said mirip named
                         jenis/varietas/spesies as the difference (same food,
                         different cultivar or country of origin) -> borrowed,
                         moisture-adjusted, labelled separately;
  * ``none``             mirip because of preparation, form or recipe,
                         berbeda, tidak dapat dinilai -> not borrowed; the
                         value comes from the model instead.

  The strict rule (identical only) is reported as a sensitivity analysis.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
FORMS_DIR = ROOT / "data_raw" / "expert_validation"
PAIRS_PATH = ROOT / "data_processed" / "expert_validation_pairs.csv"

SHEETS = {
    "TKPI-MyFCD": ("ID TKPI", "Nama pangan TKPI", "ID MyFCD", "Nama pangan MyFCD"),
    "TKPI-USDA": ("ID TKPI", "Nama pangan TKPI", "ID USDA", "Nama pangan USDA"),
    "MyFCD-USDA": ("ID MyFCD", "Nama pangan MyFCD", "ID USDA", "Nama pangan USDA"),
}
CLASS_COL = "Kelas (identik / mirip / berbeda / tidak dapat dinilai)"
DIFF_COL = "Jenis perbedaan (bila mirip/berbeda)"
CONF_COL = "Keyakinan penilaian (1–5; lihat Petunjuk)"
NOTE_COL = "Catatan / alasan"

CLASSES = ["identik", "mirip", "berbeda", "tidak dapat dinilai"]
RANK = {"identik": 3, "mirip": 2, "berbeda": 1, "tidak dapat dinilai": 0}
VARIETY = "jenis/varietas/spesies"

BORROW_IDENTICAL = "identical"
BORROW_SIMILAR = "similar_variety"
BORROW_NONE = "none"
# value_source labels written by the borrowing scripts
SOURCE_LABEL = {BORROW_IDENTICAL: "USDA_identical", BORROW_SIMILAR: "USDA_similar"}


def load_form(path: Path, rater: str) -> pd.DataFrame:
    """Long table of one rater's workbook: one row per (sheet, pair)."""
    frames = []
    for sheet, (left_id, left_name, right_id, right_name) in SHEETS.items():
        df = pd.read_excel(path, sheet_name=sheet, header=3)
        df = df[df["ID pasangan"].notna()]
        frames.append(
            pd.DataFrame(
                {
                    "sheet": sheet,
                    "pair_id": df["ID pasangan"].astype(str),
                    "left_id": df[left_id].astype(str),
                    "left_name": df[left_name],
                    "right_id": df[right_id].astype(str),
                    "right_name": df[right_name],
                    f"class_{rater}": df[CLASS_COL].str.strip().str.lower(),
                    f"difference_{rater}": df[DIFF_COL],
                    f"confidence_{rater}": pd.to_numeric(df[CONF_COL], errors="coerce"),
                    f"note_{rater}": df[NOTE_COL],
                }
            )
        )
    out = pd.concat(frames, ignore_index=True)
    unknown = set(out[f"class_{rater}"].dropna()) - set(CLASSES)
    if unknown or out[f"class_{rater}"].isna().any():
        raise ValueError(f"{path.name}: unrated pairs or unknown classes {sorted(unknown)}")
    return out


def consensus_class(classes: list[str]) -> str:
    """Most conservative class among the raters."""
    return min(classes, key=RANK.__getitem__)


def borrow_rule(classes: list[str], differences: list[object]) -> str:
    consensus = consensus_class(classes)
    if consensus == "identik":
        return BORROW_IDENTICAL
    if consensus == "mirip":
        variety = [d == VARIETY for c, d in zip(classes, differences) if c == "mirip"]
        if variety and all(variety):
            return BORROW_SIMILAR
    return BORROW_NONE


def cohen_kappa(a: pd.Series, b: pd.Series) -> float:
    """Unweighted Cohen's kappa for two raters over nominal classes."""
    labels = sorted(set(a) | set(b))
    table = pd.crosstab(pd.Categorical(a, labels), pd.Categorical(b, labels), dropna=False).to_numpy(float)
    n = table.sum()
    observed = np.trace(table) / n
    expected = float((table.sum(0) * table.sum(1)).sum()) / n**2
    return 1.0 if expected == 1 else (observed - expected) / (1 - expected)


def combine(forms: dict[str, pd.DataFrame]) -> pd.DataFrame:
    """Join the raters' tables and add consensus class, mean confidence and borrow rule."""
    raters = list(forms)
    keys = ["sheet", "pair_id", "left_id", "left_name", "right_id", "right_name"]
    pairs = forms[raters[0]]
    for rater in raters[1:]:
        pairs = pairs.merge(forms[rater], on=keys, how="outer", validate="one_to_one")
    class_cols = [f"class_{r}" for r in raters]
    diff_cols = [f"difference_{r}" for r in raters]
    pairs["agree"] = pairs[class_cols].nunique(axis=1) == 1
    pairs["consensus_class"] = [consensus_class(list(row)) for row in pairs[class_cols].itertuples(index=False)]
    pairs["confidence_mean"] = pairs[[f"confidence_{r}" for r in raters]].mean(axis=1).round(2)
    pairs["borrow_rule"] = [
        borrow_rule(list(c), list(d))
        for c, d in zip(pairs[class_cols].itertuples(index=False), pairs[diff_cols].itertuples(index=False))
    ]
    return pairs


def load_forms(forms_dir: Path = FORMS_DIR) -> pd.DataFrame:
    paths = sorted(forms_dir.glob("penilai_*.xlsx"))
    if len(paths) < 2:
        raise FileNotFoundError(f"need at least two rater workbooks in {forms_dir}")
    return combine({p.stem.removeprefix("penilai_"): load_form(p, p.stem.removeprefix("penilai_")) for p in paths})


def usda_decisions(sheet: str, pairs_path: Path = PAIRS_PATH) -> pd.DataFrame:
    """(source_food_id, usda_fdc_id) -> consensus_class, borrow_rule for one *-USDA sheet."""
    pairs = pd.read_csv(pairs_path)
    pairs = pairs[pairs["sheet"] == sheet]
    return pd.DataFrame(
        {
            "source_food_id": pairs["left_id"].astype(str),
            "usda_fdc_id": pairs["right_id"].astype(float).astype(int),
            "expert_class": pairs["consensus_class"],
            "borrow_rule": pairs["borrow_rule"],
        }
    )


def validated_links(links: pd.DataFrame, sheet: str, pairs_path: Path = PAIRS_PATH) -> pd.DataFrame:
    """Keep only the USDA links the experts allow to borrow from; add expert_class and borrow_rule."""
    decisions = usda_decisions(sheet, pairs_path)
    links = links.merge(decisions, on=["source_food_id", "usda_fdc_id"], how="inner")
    return links[links["borrow_rule"] != BORROW_NONE].copy()
