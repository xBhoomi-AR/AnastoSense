"""Surgery profile endpoints."""
from __future__ import annotations

from typing import Any
from fastapi import APIRouter, HTTPException

from backend.database import get_connection
from backend.routers.patients import patch_case
from backend.schemas import CasePatchIn


router = APIRouter(tags=["surgeries"])


@router.get("/surgeries/{case_id}")
def get_surgery(case_id: str) -> dict[str, Any]:
    conn = get_connection()
    try:
        row = conn.execute(
            "SELECT * FROM surgeries WHERE case_id = ? ORDER BY updated_at DESC LIMIT 1",
            (case_id,),
        ).fetchone()
    finally:
        conn.close()
    if row is None:
        raise HTTPException(status_code=404, detail=f"Surgery for '{case_id}' not found.")
    return dict(row)


@router.patch("/surgeries/{case_id}")
def update_surgery(case_id: str, surgery_patch: dict[str, Any]) -> dict[str, Any]:
    updated = patch_case(case_id, CasePatchIn(surgery=surgery_patch))
    return updated["surgery"]
