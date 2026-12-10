"""Surveillance event & alert log routes."""
from __future__ import annotations

import json
from typing import Any
from fastapi import APIRouter, HTTPException

from backend.database import get_connection


router = APIRouter(tags=["alerts"])


@router.get("/events/{case_id}")
def get_case_events(case_id: str) -> dict[str, Any]:
    conn = get_connection()
    try:
        exists = conn.execute("SELECT 1 FROM demo_patients WHERE case_id = ?", (case_id,)).fetchone()
        if exists is None:
            raise HTTPException(status_code=404, detail=f"Case '{case_id}' not found.")

        rows = conn.execute(
            "SELECT * FROM surveillance_events WHERE case_id = ? ORDER BY timestamp DESC LIMIT 50",
            (case_id,),
        ).fetchall()
    finally:
        conn.close()

    events = []
    for r in rows:
        d = dict(r)
        d["contributors"] = json.loads(d.pop("contributors_json") or "[]")
        events.append(d)
    return {"case_id": case_id, "events": events, "count": len(events)}
