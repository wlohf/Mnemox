"""D5: one read-only chapter projection; unknown mastery stays unknown.

Concept state is authoritative. Chapter display parameters still require
calibration, so this version exposes evidence provenance and withholds the
chapter estimate instead of inventing weights or converting legacy scores.
"""
from __future__ import annotations
from collections import defaultdict

from sqlalchemy import select
from fastapi import HTTPException

from app.models.material import Chapter, Material
from app.models.concept import Concept, ConceptLink
from app.models.learner_model import LearnerEvidence, UserConceptState
from app.models.learning_event import LearningEvent
from app.services.learner_model_service import LEARNER_MODEL_VERSION
from app.utils.utc import to_utc_iso, utc_now_db

CHAPTER_MASTERY_MODEL_VERSION = "chapter-evidence-v1-calibration-pending"
_SOURCE_GROUPS = {
    "answer": "quiz", "recall": "review", "review_result": "review",
    "application": "application", "explanation": "explanation",
}


async def get_chapter_masteries(db, user_id: int, chapter_ids=None) -> dict[int, dict]:
    """Batch all reads, so maps/reports never add four queries per chapter."""
    query = select(Chapter.id).join(Material).where(Material.user_id == user_id)
    if chapter_ids is not None:
        query = query.where(Chapter.id.in_(chapter_ids))
    owned_ids = list((await db.scalars(query)).all())
    if not owned_ids:
        return {}
    links = (await db.execute(
        select(ConceptLink.target_id, Concept.id).join(Concept, Concept.id == ConceptLink.concept_id).where(
            Concept.user_id == user_id, ConceptLink.user_id == user_id,
            ConceptLink.target_type == "chapter", ConceptLink.target_id.in_(owned_ids),
        )
    )).all()
    concepts_by_chapter = defaultdict(set)
    for chapter_id, concept_id in links:
        concepts_by_chapter[chapter_id].add(concept_id)
    all_concepts = {concept_id for _, concept_id in links}
    evidence_by_concept = defaultdict(list)
    states = {}
    if all_concepts:
        pairs = (await db.execute(
            select(LearnerEvidence, LearningEvent).join(
                LearningEvent, LearningEvent.id == LearnerEvidence.source_event_id
            ).where(
                LearnerEvidence.user_id == user_id, LearningEvent.user_id == user_id,
                LearnerEvidence.concept_id.in_(all_concepts),
                LearnerEvidence.evidence_category == "direct",
                LearnerEvidence.evidence_type.in_(tuple(_SOURCE_GROUPS)),
                LearnerEvidence.reliability > 0,
            )
        )).all()
        for evidence, event in pairs:
            payload = event.event_data or {}
            if not payload.get("revoked") and not payload.get("retracted"):
                evidence_by_concept[evidence.concept_id].append(evidence)
        states = {state.concept_id: state for state in (await db.scalars(select(UserConceptState).where(
            UserConceptState.user_id == user_id, UserConceptState.concept_id.in_(all_concepts),
            UserConceptState.model_version == LEARNER_MODEL_VERSION,
        ))).all()}
    as_of = to_utc_iso(utc_now_db())
    results = {}
    for chapter_id in owned_ids:
        concept_ids = concepts_by_chapter[chapter_id]
        sources = {key: set() for key in ("quiz", "review", "application", "explanation")}
        observed = {cid for cid in concept_ids if evidence_by_concept[cid]}
        latest = None
        for cid in observed:
            for evidence in evidence_by_concept[cid]:
                # Multiple concept rows from one attempt are still one source.
                sources[_SOURCE_GROUPS[evidence.evidence_type]].add(evidence.source_event_id)
                latest = max(latest, evidence.observed_at) if latest else evidence.observed_at
        current_states = [states[cid] for cid in observed if cid in states]
        source_count = sum(bool(ids) for ids in sources.values())
        reason = (
            "no_concepts" if not concept_ids else
            "evidence_insufficient" if not observed or source_count < 2 else
            "projection_pending" if len(current_states) != len(observed) else
            "calibration_pending"
        )
        results[chapter_id] = {
            "chapter_id": chapter_id, "estimate": None,
            # Diagnostic means describe observed current-model concept states,
            # and are never presented as calibrated whole-chapter certainty.
            "confidence": round(sum(float(s.confidence) for s in current_states) / len(current_states), 4) if current_states else 0.0,
            "coverage": round(len(observed) / len(concept_ids), 4) if concept_ids else 0.0,
            "observed_concepts": len(observed), "total_concepts": len(concept_ids),
            "forgetting_risk": round(sum(float(s.forgetting_risk) for s in current_states) / len(current_states), 4) if current_states else None,
            "source_counts": {key: len(ids) for key, ids in sources.items()},
            "model_version": CHAPTER_MASTERY_MODEL_VERSION,
            "concept_model_version": LEARNER_MODEL_VERSION,
            "evidence_insufficient": True, "reason": reason, "as_of": as_of,
            "last_evidence_at": to_utc_iso(latest) if latest else None,
        }
    return results


async def get_chapter_mastery(db, user_id: int, chapter_id: int) -> dict:
    projection = (await get_chapter_masteries(db, user_id, [chapter_id])).get(chapter_id)
    if projection is None:
        raise HTTPException(404, "章节不存在")
    return projection
