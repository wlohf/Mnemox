"""D5: read-only chapter evidence coverage; never turn an AI score into mastery.

The existing concept model remains authoritative. Chapter display thresholds
have not been calibrated/approved, so this projection explicitly withholds a
chapter percentage rather than inventing weights for unknown concepts.
"""
from __future__ import annotations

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


async def get_chapter_mastery(db, user_id: int, chapter_id: int) -> dict:
    """Return user-owned evidence and persisted concept states without writes.

    No legacy Chapter.mastery_level and no reading-duration signal enters the
    numeric estimate. Revoked source events cannot count as independent proof.
    """
    owned = await db.scalar(select(Chapter.id).join(Material).where(
        Chapter.id == chapter_id, Material.user_id == user_id))
    if owned is None:
        raise HTTPException(404, "章节不存在")
    concept_ids = list((await db.scalars(
        select(Concept.id).join(ConceptLink, ConceptLink.concept_id == Concept.id).where(
            Concept.user_id == user_id, ConceptLink.user_id == user_id,
            ConceptLink.target_type == "chapter", ConceptLink.target_id == chapter_id,
        ).distinct()
    )).all())
    source_sets = {key: set() for key in ("quiz", "review", "application", "explanation")}
    observed = set()
    latest = None
    if concept_ids:
        pairs = (await db.execute(
            select(LearnerEvidence, LearningEvent).join(
                LearningEvent, LearningEvent.id == LearnerEvidence.source_event_id
            ).where(
                LearnerEvidence.user_id == user_id,
                LearningEvent.user_id == user_id,
                LearnerEvidence.concept_id.in_(concept_ids),
                LearnerEvidence.evidence_category == "direct",
                LearnerEvidence.evidence_type.in_(tuple(_SOURCE_GROUPS)),
                LearnerEvidence.reliability > 0,
            )
        )).all()
        for evidence, event in pairs:
            if (event.event_data or {}).get("revoked") or (event.event_data or {}).get("retracted"):
                continue
            observed.add(evidence.concept_id)
            # An event can yield multiple concept rows; it is still one source.
            source_sets[_SOURCE_GROUPS[evidence.evidence_type]].add(evidence.source_event_id)
            latest = max(latest, evidence.observed_at) if latest else evidence.observed_at
    states = list((await db.scalars(select(UserConceptState).where(
        UserConceptState.user_id == user_id,
        UserConceptState.concept_id.in_(observed),
        UserConceptState.model_version == LEARNER_MODEL_VERSION,
    ))).all()) if observed else []
    source_count = sum(bool(ids) for ids in source_sets.values())
    reason = (
        "no_concepts" if not concept_ids else
        "evidence_insufficient" if not observed or source_count < 2 else
        "projection_pending" if len(states) != len(observed) else
        "calibration_pending"
    )
    return {
        "chapter_id": chapter_id, "estimate": None,
        # Means summarize only observed, current-version concept projections.
        # These are provenance diagnostics, not unvalidated chapter mastery.
        "confidence": round(sum(float(s.confidence) for s in states) / len(states), 4) if states else 0.0,
        "coverage": round(len(observed) / len(concept_ids), 4) if concept_ids else 0.0,
        "observed_concepts": len(observed), "total_concepts": len(concept_ids),
        "forgetting_risk": round(sum(float(s.forgetting_risk) for s in states) / len(states), 4) if states else None,
        "source_counts": {key: len(ids) for key, ids in source_sets.items()},
        "model_version": CHAPTER_MASTERY_MODEL_VERSION,
        "concept_model_version": LEARNER_MODEL_VERSION,
        "evidence_insufficient": True, "reason": reason,
        "as_of": to_utc_iso(utc_now_db()),
        "last_evidence_at": to_utc_iso(latest) if latest else None,
    }
