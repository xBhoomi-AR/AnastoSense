"""Evidence registry, prevention hub content, and research filter service."""
from __future__ import annotations

import json
from typing import Any

from backend.config import settings


def load_references() -> dict[str, Any]:
    path = settings.research_dir / "references.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_evidence_claims() -> dict[str, Any]:
    path = settings.research_dir / "evidence_claims.json"
    return json.loads(path.read_text(encoding="utf-8"))


def load_prevention_content() -> dict[str, Any]:
    path = settings.research_dir / "prevention_content.json"
    return json.loads(path.read_text(encoding="utf-8"))


def query_references(
    q: str | None = None,
    phase: str | None = None,
    evidence_type: str | None = None,
) -> list[dict[str, Any]]:
    refs = load_references().get("references", [])
    results = []
    q_norm = (q or "").strip().lower()
    phase_norm = (phase or "").strip().lower()
    ev_norm = (evidence_type or "").strip().lower()

    for ref in refs:
        if phase_norm and phase_norm != "all" and (ref.get("phase") or "").lower() != phase_norm:
            continue
        if ev_norm and ev_norm != "all" and ev_norm not in (ref.get("study_design") or "").lower():
            continue
        if q_norm:
            haystack = " ".join(
                str(ref.get(k, "")) for k in ("title", "authors", "journal", "key_finding", "limitation", "population")
            ).lower()
            if q_norm not in haystack:
                continue
        results.append(ref)
    return results


def get_prevention_topic(topic_id: str) -> dict[str, Any] | None:
    content = load_prevention_content()
    refs_map = {r["reference_id"]: r for r in load_references().get("references", [])}
    for topic in content.get("topics", []):
        if topic["topic_id"] == topic_id:
            enriched = dict(topic)
            enriched["references"] = [
                refs_map[rid] for rid in topic.get("reference_ids", []) if rid in refs_map
            ]
            return enriched
    return None
