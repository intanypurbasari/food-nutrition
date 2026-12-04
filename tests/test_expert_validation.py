"""Tests for src.integration.expert_validation (consensus, borrow rule, kappa)."""

import pandas as pd
import pytest

from src.integration.expert_validation import (
    BORROW_IDENTICAL,
    BORROW_NONE,
    BORROW_SIMILAR,
    VARIETY,
    borrow_rule,
    cohen_kappa,
    combine,
    consensus_class,
)


def test_consensus_is_most_conservative_class():
    assert consensus_class(["identik", "mirip"]) == "mirip"
    assert consensus_class(["identik", "identik"]) == "identik"
    assert consensus_class(["berbeda", "tidak dapat dinilai"]) == "tidak dapat dinilai"


def test_borrow_rule():
    assert borrow_rule(["identik", "identik"], [None, None]) == BORROW_IDENTICAL
    assert borrow_rule(["mirip", "mirip"], [VARIETY, VARIETY]) == BORROW_SIMILAR
    # one rater says identical, the other similar by variety -> similar
    assert borrow_rule(["identik", "mirip"], [None, VARIETY]) == BORROW_SIMILAR
    # similar because of preparation -> not borrowed
    assert borrow_rule(["mirip", "mirip"], [VARIETY, "cara olah/pemasakan"]) == BORROW_NONE
    assert borrow_rule(["mirip", "mirip"], [None, None]) == BORROW_NONE
    assert borrow_rule(["berbeda", "identik"], [VARIETY, None]) == BORROW_NONE


def test_cohen_kappa():
    a = pd.Series(["identik", "mirip", "berbeda", "berbeda"])
    assert cohen_kappa(a, a) == pytest.approx(1.0)
    b = pd.Series(["mirip", "mirip", "berbeda", "berbeda"])
    # observed 0.75, expected (1*0 + 1*2 + 2*2)/16 = 0.375 -> kappa 0.6
    assert cohen_kappa(a, b) == pytest.approx(0.6)


def test_combine_two_raters():
    keys = {"sheet": ["TKPI-USDA"] * 2, "pair_id": ["TU-1", "TU-2"], "left_id": ["tkpi_1", "tkpi_2"],
            "left_name": ["a", "b"], "right_id": ["1", "2"], "right_name": ["A", "B"]}
    forms = {
        "A": pd.DataFrame({**keys, "class_A": ["identik", "mirip"], "difference_A": [None, VARIETY],
                           "confidence_A": [5, 4], "note_A": [None, None]}),
        "B": pd.DataFrame({**keys, "class_B": ["mirip", "mirip"], "difference_B": [VARIETY, VARIETY],
                           "confidence_B": [4, None], "note_B": [None, None]}),
    }
    pairs = combine(forms)
    assert pairs["consensus_class"].tolist() == ["mirip", "mirip"]
    assert pairs["agree"].tolist() == [False, True]
    assert pairs["borrow_rule"].tolist() == [BORROW_SIMILAR, BORROW_SIMILAR]
    assert pairs["confidence_mean"].tolist() == [4.5, 4.0]
