"""Stage-A learning roadmap API: diagnose -> draft -> confirm."""
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.routers.auth import get_current_user
from app.services.roadmap_diagnostic_service import (
    RoadmapDiagnosticConflict,
    complete_diagnostic,
    get_diagnostic,
    next_question,
    start_diagnostic,
    submit_answer,
)
from app.services.roadmap_version_service import (
    RoadmapVersionConflict,
    confirm_draft,
    create_draft,
    current_view,
    dismiss_draft,
    get_draft,
)

router = APIRouter()

DirectionKey = Literal["auto", "ai_application", "english", "general"]


class DiagnosticStartRequest(BaseModel):
    goal_id: int = Field(ge=1)
    direction_key: DirectionKey = "auto"
    conversation_id: int | None = Field(default=None, ge=1)


class DiagnosticAnswerRequest(BaseModel):
    node_key: str = Field(min_length=1, max_length=100)
    answer: str = Field(min_length=1, max_length=12000)
    hint_used: bool = False
    client_answer_id: UUID


class DraftCreateRequest(BaseModel):
    goal_id: int = Field(ge=1)
    diagnostic_run_id: int | None = Field(default=None, ge=1)
    direction_key: DirectionKey = "auto"
    use_ai_summary: bool = True


class DraftConfirmRequest(BaseModel):
    expected_revision: int = Field(ge=1)
    preview_hash: str = Field(min_length=64, max_length=64)
    auto_shift_unlocked: bool = False
    direction_change_acknowledged: bool = False


def _conflict(exc: RoadmapDiagnosticConflict | RoadmapVersionConflict) -> HTTPException:
    return HTTPException(
        status_code=409,
        detail={"code": exc.code, "message": exc.message},
    )


@router.get("/current")
async def get_current_learning_roadmap(
    goal_id: int | None = Query(default=None, ge=1),
    direction_key: DirectionKey = "auto",
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    result = await current_view(
        db,
        int(current_user.id),
        goal_id=goal_id,
        direction_key=direction_key,
    )
    if result is None:
        raise HTTPException(status_code=404, detail="目标不存在或无权访问")
    return result


@router.post("/diagnostics")
async def create_diagnostic(
    body: DiagnosticStartRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return await start_diagnostic(
            db,
            int(current_user.id),
            body.goal_id,
            direction_key=body.direction_key,
            conversation_id=body.conversation_id,
        )
    except RoadmapDiagnosticConflict as exc:
        raise _conflict(exc) from exc


@router.get("/diagnostics/{run_id}")
async def read_diagnostic(
    run_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await get_diagnostic(db, int(current_user.id), run_id)


@router.post("/diagnostics/{run_id}/question")
async def get_next_diagnostic_question(
    run_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return await next_question(db, int(current_user.id), run_id)
    except RoadmapDiagnosticConflict as exc:
        raise _conflict(exc) from exc


@router.post("/diagnostics/{run_id}/answers")
async def answer_diagnostic_question(
    run_id: int,
    body: DiagnosticAnswerRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return await submit_answer(
            db,
            int(current_user.id),
            run_id,
            node_key=body.node_key,
            answer=body.answer,
            hint_used=body.hint_used,
            client_answer_id=str(body.client_answer_id),
        )
    except RoadmapDiagnosticConflict as exc:
        raise _conflict(exc) from exc


@router.post("/diagnostics/{run_id}/complete")
async def finish_diagnostic(
    run_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return await complete_diagnostic(db, int(current_user.id), run_id)
    except RoadmapDiagnosticConflict as exc:
        raise _conflict(exc) from exc


@router.post("/drafts")
async def create_roadmap_draft(
    body: DraftCreateRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await create_draft(
        db,
        int(current_user.id),
        goal_id=body.goal_id,
        diagnostic_run_id=body.diagnostic_run_id,
        direction_key=body.direction_key,
        use_ai_summary=body.use_ai_summary,
    )


@router.get("/drafts/{draft_id}")
async def read_roadmap_draft(
    draft_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return await get_draft(db, int(current_user.id), draft_id)


@router.post("/drafts/{draft_id}/confirm")
async def confirm_roadmap_draft(
    draft_id: int,
    body: DraftConfirmRequest,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return await confirm_draft(
            db,
            int(current_user.id),
            draft_id,
            expected_revision=body.expected_revision,
            preview_hash=body.preview_hash,
            auto_shift_unlocked=body.auto_shift_unlocked,
            direction_change_acknowledged=body.direction_change_acknowledged,
        )
    except RoadmapVersionConflict as exc:
        raise _conflict(exc) from exc


@router.post("/drafts/{draft_id}/dismiss")
async def dismiss_roadmap_draft(
    draft_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    try:
        return await dismiss_draft(db, int(current_user.id), draft_id)
    except RoadmapVersionConflict as exc:
        raise _conflict(exc) from exc
