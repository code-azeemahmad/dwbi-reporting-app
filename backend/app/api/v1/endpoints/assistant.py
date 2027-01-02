"""Questions in everyday language (ADR-025) and spoken reports (ADR-026)."""

import time
from typing import Annotated, Literal

from fastapi import APIRouter, BackgroundTasks, Depends, Request

from app.analytics.query_builder import Filters
from app.api.v1.endpoints.analytics import WarehouseDep
from app.assistant import llm
from app.assistant.question_form import INSTRUCTIONS
from app.dependencies.auth import CurrentPrincipal, DbSession, SettingsDep
from app.schemas.assistant import AskRequest, AskResponse, AssistantStatus
from app.schemas.report_draft import ReportDraft, ReportDraftRequest
from app.services import assistant_service, report_draft_service
from app.services.analytics_service import authorise
from app.services.rate_limit import Check

WARM_UP_EVERY_SECONDS = 120
Use = Literal["questions", "reports"]
router = APIRouter(prefix="/assistant", tags=["assistant"])


def get_form_filler(request: Request, settings: SettingsDep) -> llm.FormFiller | None:
    """Built when first needed: loading LangChain takes a second or more."""
    state = request.app.state
    if not hasattr(state, "form_filler"):
        state.form_filler = llm.build_form_filler(settings)
    return state.form_filler


def get_limits(request: Request, principal: CurrentPrincipal) -> tuple[Check, ...]:
    """Per person, and for everybody together: a model is slow or has a daily quota."""
    state = request.app.state
    return (
        (state.assistant_limiter, str(principal.id)),
        (state.assistant_total_limiter, "everybody"),
    )


LimitsDep = Annotated[tuple[Check, ...], Depends(get_limits)]
FormFillerDep = Annotated[llm.FormFiller | None, Depends(get_form_filler)]


def _may_warm_up(request: Request, use: Use) -> bool:
    """Once in a while is enough, however many pages are opened."""
    state, now = request.app.state, time.monotonic()
    warmed_at: dict[str, float] = getattr(state, "assistant_warmed_at", {})
    if now - warmed_at.get(use, float("-inf")) < WARM_UP_EVERY_SECONDS:
        return False
    state.assistant_warmed_at = warmed_at | {use: now}
    return True


@router.get("/status", response_model=AssistantStatus)
async def assistant_status(
    request: Request,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
    background: BackgroundTasks,
    use: Use = "questions",
):
    """Whether the model can be used. Asking for it also gets a local model ready."""
    if use == "questions":
        authorise(principal, Filters())
        instructions = INSTRUCTIONS
    else:
        report_draft_service.own_departments(principal)
        instructions = await report_draft_service.warm_up_instructions(db)
    # Gives the connection back: loading a model can take most of a minute.
    await db.commit()
    available = await llm.is_ready(settings)
    if available and _may_warm_up(request, use):
        background.add_task(llm.warm_up, settings, instructions)
    return AssistantStatus(available=available, provider=settings.ai_provider)


@router.post("/ask", response_model=AskResponse)
async def ask(
    body: AskRequest,
    limits: LimitsDep,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
    warehouse: WarehouseDep,
    filler: FormFillerDep,
):
    return await assistant_service.ask(db, settings, warehouse, principal, filler, limits, body)


@router.post("/report-draft", response_model=ReportDraft)
async def report_draft(
    body: ReportDraftRequest,
    limits: LimitsDep,
    principal: CurrentPrincipal,
    db: DbSession,
    settings: SettingsDep,
    filler: FormFillerDep,
):
    """What was said, as a suggestion for the report form. Nothing is saved."""
    return await report_draft_service.draft_report(
        db, settings, principal, filler, limits, body.text
    )
