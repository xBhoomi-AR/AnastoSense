"""Adapted 7-item checklist scoring, modifiers, and upgrade-only override service."""
from __future__ import annotations

from datetime import datetime, timezone, timedelta
from typing import Any

from backend.models import (
    CHECKLIST_DISCLOSURE,
    CHECKLIST_MODEL_ID,
    NON_SCORED_MODIFIER_LABELS,
    UNVERIFIED_TIER_CLAIMS,
)
from backend.schemas import ChecklistEvaluateIn, ChecklistEvaluateOut, OverrideChoice


TIER_RANK = {"low": 1, "moderate": 2, "high": 3}


def _now_ist_iso() -> str:
    return datetime.now(timezone(timedelta(hours=5, minutes=30))).isoformat(timespec="seconds")


def evaluate_checklist(payload: ChecklistEvaluateIn) -> ChecklistEvaluateOut:
    """Evaluate the adapted 7-item prototype checklist without blending modifiers."""
    items_dict = payload.items.model_dump()
    modifiers_dict = payload.modifiers.model_dump()

    confirmed_positives = sum(1 for v in items_dict.values() if v == "yes")
    confirmed_negatives = sum(1 for v in items_dict.values() if v == "no")
    unknown_count = sum(1 for v in items_dict.values() if v == "unknown")
    na_count = sum(1 for v in items_dict.values() if v == "na")
    applicable_count = 7 - na_count
    assessed_count = confirmed_positives + confirmed_negatives

    min_possible = confirmed_positives
    max_possible = confirmed_positives + unknown_count

    if unknown_count > 0:
        assessment_status = "incomplete"
        raw_score: int | None = None
        calculated_tier = "incomplete"
    else:
        assessment_status = "complete"
        raw_score = confirmed_positives
        if raw_score <= 3:
            calculated_tier = "low"
        elif raw_score <= 5:
            calculated_tier = "moderate"
        else:
            calculated_tier = "high"

    # Non-scored modifiers trigger advisory without altering raw_score
    active_modifier_notes = [
        NON_SCORED_MODIFIER_LABELS[key]
        for key, checked in modifiers_dict.items()
        if checked and key in NON_SCORED_MODIFIER_LABELS
    ]
    clinical_modifier_advisory = len(active_modifier_notes) > 0

    # Upgrade-only clinician override
    override_choice: OverrideChoice = payload.override_choice
    rationale = (payload.override_rationale or "").strip() or None
    override_active = override_choice != "auto"
    override_blocked_reason: str | None = None
    override_timestamp: str | None = None

    effective_tier = calculated_tier
    if override_active:
        if assessment_status == "incomplete":
            override_blocked_reason = (
                "Incomplete assessment cannot be converted into a validated final tier via override."
            )
            effective_tier = "incomplete"
        elif not rationale:
            override_blocked_reason = "Mandatory non-blank Clinical Rationale Note is required for override."
        else:
            target_tier = "moderate" if override_choice == "upgrade_moderate" else "high"
            if TIER_RANK[target_tier] < TIER_RANK[calculated_tier]:
                override_blocked_reason = (
                    f"Only upgrades are allowed (cannot downgrade calculated tier '{calculated_tier}' to '{target_tier}')."
                )
            else:
                effective_tier = target_tier
                override_timestamp = _now_ist_iso()

    return ChecklistEvaluateOut(
        model_id=CHECKLIST_MODEL_ID,
        clinical_validation=False,
        disclosure=CHECKLIST_DISCLOSURE,
        assessment_status=assessment_status,
        assessed_count=assessed_count,
        applicable_count=applicable_count,
        unknown_count=unknown_count,
        na_count=na_count,
        confirmed_positives=confirmed_positives,
        min_possible_score=min_possible,
        max_possible_score=max_possible,
        maximum_score=7,
        raw_score=raw_score,
        calculated_tier=calculated_tier,  # type: ignore[arg-type]
        effective_tier=effective_tier,  # type: ignore[arg-type]
        tier_metadata=UNVERIFIED_TIER_CLAIMS[effective_tier],
        items=items_dict,
        modifiers=modifiers_dict,
        clinical_modifier_advisory=clinical_modifier_advisory,
        modifier_advisory_notes=active_modifier_notes,
        override_active=override_active and override_blocked_reason is None,
        override_choice=override_choice,
        override_rationale=rationale,
        override_timestamp=override_timestamp,
        override_blocked_reason=override_blocked_reason,
    )
