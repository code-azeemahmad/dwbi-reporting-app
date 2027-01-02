"""Questions in everyday language for chairmen and administrators (ADR-025)."""

import time
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Request

from app.analytics.query_builder import Filters
from app.api.v1.endpoints.analytics import WarehouseDep
from app.assistant import llm
from app.assistant.question_form import INSTRUCTIONS
from app.dependencies.auth import CurrentPrincipal, DbSession, SettingsDep
from app.schemas.assistant import AskRequest, AskResponse, AssistantStatus
from app.services import assistant_service
from app.services.analytics_service import authorise

WARM_UP_EVERY_SECONDS = 120
router = APIRouter(prefix="/assistant", tags=["assistant"])


def get_form_filler(request: Request, settings: SettingsDep) -> llm.FormFiller | None:
    """Built when first needed: loading LangChain takes a second or more."""
    state = request.app.state
    if not hasattr(state, "form_filler"):
        state.form_filler = llm.build_form_filler(settings)
    return state.form_filler


FormFillerDep = Annotated[llm.FormFiller | None, Depends(get_form_filler)]


def _may_warm_up(request: Request) -> bool:
    """Once in a while is enough, however many dashboards are opened."""
    state, now = request.app.state, time.monotonic()
    if now - getattr(state, "assistant_warmed_at", float("-inf")) < WARM_UP_EVERY_SECONDS:
        return False
    state.assistant_warmed_at = now
    return True


@router.get("/status", response_model=AssistantStatus)
async def assistant_status(
    request: Request,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
    background: BackgroundTasks,
):
    """Whether questions can be asked. Asking for it also loads the local model."""
    authorise(principal, Filters())
    # Gives the connection back: loading a model can take most of a minute.
    await db.commit()
    available = await llm.is_ready(settings)
    if available and _may_warm_up(request):
        background.add_task(llm.warm_up, settings, INSTRUCTIONS)
    return AssistantStatus(available=available, provider=settings.ai_provider)


@router.post("/ask", response_model=AskResponse)
async def ask(
    body: AskRequest,
    request: Request,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
    warehouse: WarehouseDep,
    filler: FormFillerDep,
):
    limit = request.app.state.assistant_limiter
    return await assistant_service.ask(db, settings, warehouse, principal, filler, limit, body)
