"""Comprehensive tests for the adapted 7-item checklist, boundaries, modifiers, and override rules."""
from __future__ import annotations

import itertools
from backend.schemas import ChecklistEvaluateIn, ChecklistItemsIn, NonScoredModifiersIn
from backend.services.risk import evaluate_checklist


ITEM_KEYS = [
    "male_sex",
    "bmi_ge_25",
    "anastomosis_lt_10cm",
    "cardiac_disease",
    "diabetes",
    "intraop_complications",
    "transfusion_gt_2",
]


def test_all_128_binary_combinations_and_tier_boundaries():
    seen = 0
    for bits in itertools.product(["no", "yes"], repeat=7):
        seen += 1
        item_map = dict(zip(ITEM_KEYS, bits))
        res = evaluate_checklist(ChecklistEvaluateIn(items=ChecklistItemsIn(**item_map), save_to_db=False))
        expected_score = sum(1 for b in bits if b == "yes")
        assert res.assessment_status == "complete"
        assert res.raw_score == expected_score
        assert res.confirmed_positives == expected_score
        if expected_score <= 3:
            assert res.calculated_tier == "low"
        elif expected_score <= 5:
            assert res.calculated_tier == "moderate"
        else:
            assert res.calculated_tier == "high"
        assert res.effective_tier == res.calculated_tier
        assert res.clinical_validation is False
        assert "not Dekker's original score" in res.disclosure
    assert seen == 128


def test_exact_boundaries_3_4_and_5_6():
    def _score_k(k: int):
        vals = {key: ("yes" if idx < k else "no") for idx, key in enumerate(ITEM_KEYS)}
        return evaluate_checklist(ChecklistEvaluateIn(items=ChecklistItemsIn(**vals), save_to_db=False))

    assert _score_k(3).calculated_tier == "low"
    assert _score_k(4).calculated_tier == "moderate"
    assert _score_k(5).calculated_tier == "moderate"
    assert _score_k(6).calculated_tier == "high"


def test_unknown_and_na_handling_incomplete_never_final_tier():
    res = evaluate_checklist(
        ChecklistEvaluateIn(
            items=ChecklistItemsIn(
                male_sex="yes",
                bmi_ge_25="yes",
                anastomosis_lt_10cm="na",
                cardiac_disease="no",
                diabetes="no",
                intraop_complications="unknown",
                transfusion_gt_2="unknown",
            ),
            save_to_db=False,
        )
    )
    assert res.assessment_status == "incomplete"
    assert res.raw_score is None
    assert res.calculated_tier == "incomplete"
    assert res.effective_tier == "incomplete"
    assert res.confirmed_positives == 2
    assert res.min_possible_score == 2
    assert res.max_possible_score == 4
    assert res.na_count == 1
    assert res.unknown_count == 2
    assert res.assessed_count == 4
    assert res.applicable_count == 6


def test_modifiers_leave_raw_score_unchanged():
    base_items = ChecklistItemsIn(
        male_sex="yes", bmi_ge_25="no", anastomosis_lt_10cm="no",
        cardiac_disease="no", diabetes="no", intraop_complications="no", transfusion_gt_2="no",
    )
    res = evaluate_checklist(
        ChecklistEvaluateIn(
            items=base_items,
            modifiers=NonScoredModifiersIn(
                neoadjuvant_radiotherapy=True,
                operation_gt_3h=True,
                incomplete_doughnut_or_air_leak=True,
            ),
            save_to_db=False,
        )
    )
    assert res.raw_score == 1
    assert res.calculated_tier == "low"
    assert res.clinical_modifier_advisory is True
    assert len(res.modifier_advisory_notes) == 3


def test_override_upgrade_only_rationale_and_incomplete_protection():
    low_items = ChecklistItemsIn(
        male_sex="yes", bmi_ge_25="no", anastomosis_lt_10cm="no",
        cardiac_disease="no", diabetes="no", intraop_complications="no", transfusion_gt_2="no",
    )
    # Blank rationale rejected
    res_blank = evaluate_checklist(
        ChecklistEvaluateIn(items=low_items, override_choice="upgrade_high", override_rationale="   ", save_to_db=False)
    )
    assert res_blank.override_active is False
    assert res_blank.override_blocked_reason is not None
    assert res_blank.effective_tier == "low"

    # Valid upgrade preserves raw score and calculated tier
    res_ok = evaluate_checklist(
        ChecklistEvaluateIn(
            items=low_items,
            override_choice="upgrade_high",
            override_rationale="Positive air-leak test with vasopressors.",
            save_to_db=False,
        )
    )
    assert res_ok.override_active is True
    assert res_ok.raw_score == 1
    assert res_ok.calculated_tier == "low"
    assert res_ok.effective_tier == "high"
    assert res_ok.override_timestamp is not None

    # Downgrade blocked
    high_items = ChecklistItemsIn(**{k: "yes" for k in ITEM_KEYS})
    res_down = evaluate_checklist(
        ChecklistEvaluateIn(
            items=high_items,
            override_choice="upgrade_moderate",
            override_rationale="Attempt downgrade",
            save_to_db=False,
        )
    )
    assert res_down.override_active is False
    assert "Only upgrades are allowed" in (res_down.override_blocked_reason or "")
    assert res_down.effective_tier == "high"

    # Cannot convert incomplete assessment to final tier
    inc_items = ChecklistItemsIn(male_sex="yes")
    res_inc = evaluate_checklist(
        ChecklistEvaluateIn(
            items=inc_items,
            override_choice="upgrade_high",
            override_rationale="Should remain incomplete",
            save_to_db=False,
        )
    )
    assert res_inc.override_active is False
    assert res_inc.effective_tier == "incomplete"
