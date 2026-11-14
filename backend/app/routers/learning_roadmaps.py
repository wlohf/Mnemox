"""User-scoped, strictly read-only learning-roadmap MVP."""
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.routers.auth import get_current_user
from app.services.learning_roadmap_service import current_roadmap

router = APIRouter()


@router.get("/current")
async def get_current_learning_roadmap(
    goal_id: int | None = Query(default=None, ge=1),
    direction_key: Literal["auto", "ai_application", "english", "general"] = "auto",
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Candidate route only. Does not create tasks, score mastery or call LLMs."""
    result = await current_roadmap(
        db, int(current_user.id), goal_id=goal_id, direction_key=direction_key,
    )
    if result is None:
        raise HTTPException(status_code=404, detail="目标不存在或无权访问")
    return result
