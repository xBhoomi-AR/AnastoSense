"""Prevention hub & evidence registry routes."""
from __future__ import annotations

from typing import Any
from fastapi import APIRouter, HTTPException, Query

from backend.services.evidence import (
    get_prevention_topic,
    load_evidence_claims,
    load_prevention_content,
    query_references,
)


router = APIRouter(tags=["prevention"])


@router.get("/prevention/topics")
def list_prevention_topics() -> dict[str, Any]:
    return load_prevention_content()


@router.get("/prevention/topics/{topic_id}")
def read_prevention_topic(topic_id: str) -> dict[str, Any]:
    topic = get_prevention_topic(topic_id)
    if topic is None:
        raise HTTPException(status_code=404, detail=f"Prevention topic '{topic_id}' not found.")
    return topic


@router.get("/evidence")
def list_evidence(
    q: str | None = Query(default=None),
    phase: str | None = Query(default=None),
    evidence_type: str | None = Query(default=None),
) -> dict[str, Any]:
    refs = query_references(q=q, phase=phase, evidence_type=evidence_type)
    claims = load_evidence_claims().get("claims", [])
    return {
        "references": refs,
        "count": len(refs),
        "claims_audit": claims,
    }
