"""The language model behind the assistants: Ollama on this computer, or Gemini (ADR-025).

LangChain is imported only when a model is first needed, so the rest of the API starts as fast
as before and works without it.
"""

import asyncio
import logging
from collections.abc import Sequence
from typing import Any, Protocol

import httpx
from pydantic import BaseModel, ValidationError

from app.core.config import Settings
from app.core.errors import ServiceUnavailableError

logger = logging.getLogger(__name__)

# (role, text), as LangChain accepts them: "system", "human" or "ai".
Message = tuple[str, str]

KEEP_LOADED = "15m"
CONTEXT_TOKENS = 4096
ANSWER_TOKENS = 700
STATUS_TIMEOUT_SECONDS = 3
GEMINI_ATTEMPTS = 2  # Google sometimes answers "busy" once; the time limit covers both
WARM_UP_TIMEOUT_SECONDS = 180  # nobody waits for it


class AssistantUnavailableError(ServiceUnavailableError):
    code = "assistant_unavailable"

    def __init__(self) -> None:
        super().__init__("The assistant is not available right now. Everything else still works.")


class UnreadableAnswerError(Exception):
    """The model answered, but not in the form it was given."""


class FormFiller(Protocol):
    """What the graphs need from a model: fill in a form from a conversation."""

    async def fill[F: BaseModel](self, form: type[F], messages: Sequence[Message]) -> F: ...


class ChatFormFiller:
    """Any LangChain chat model, limited to answers that fit the form's JSON schema."""

    def __init__(self, model: Any, timeout_seconds: float) -> None:
        self._model = model
        self._timeout = timeout_seconds

    async def fill[F: BaseModel](self, form: type[F], messages: Sequence[Message]) -> F:
        from langchain_core.exceptions import OutputParserException

        chain = self._model.with_structured_output(form, method="json_schema")
        try:
            filled = await asyncio.wait_for(chain.ainvoke(list(messages)), self._timeout)
        except (OutputParserException, ValidationError) as error:
            raise UnreadableAnswerError from error
        except Exception as error:
            # The type only: messages can hold the question, an address or a key.
            logger.warning("assistant model failed: %s", type(error).__name__)
            raise AssistantUnavailableError from error
        if not isinstance(filled, form):
            raise UnreadableAnswerError
        return filled


def _ollama(settings: Settings) -> Any:
    from langchain_ollama import ChatOllama

    return ChatOllama(
        model=settings.ollama_model,
        base_url=settings.ollama_base_url,
        temperature=0,
        reasoning=False,
        num_ctx=CONTEXT_TOKENS,
        num_predict=ANSWER_TOKENS,
        keep_alive=KEEP_LOADED,
    )


def _gemini(settings: Settings) -> Any:
    from langchain_google_genai import ChatGoogleGenerativeAI

    assert settings.gemini_api_key is not None  # noqa: S101 - checked by the settings
    return ChatGoogleGenerativeAI(
        model=settings.gemini_model,
        google_api_key=settings.gemini_api_key.get_secret_value(),
        max_output_tokens=ANSWER_TOKENS,
        max_retries=GEMINI_ATTEMPTS,
        timeout=settings.ai_timeout_seconds,
    )


def build_form_filler(settings: Settings) -> FormFiller | None:
    """The configured model. It never changes to another provider by itself."""
    if settings.ai_provider == "none":
        return None
    model = _ollama(settings) if settings.ai_provider == "ollama" else _gemini(settings)
    return ChatFormFiller(model, settings.ai_timeout_seconds)


async def is_ready(settings: Settings) -> bool:
    """Whether a question could be answered now: for Ollama, that the model is installed."""
    if settings.ai_provider != "ollama":
        return settings.ai_provider == "gemini"
    try:
        async with httpx.AsyncClient(timeout=STATUS_TIMEOUT_SECONDS) as client:
            response = await client.get(f"{settings.ollama_base_url}/api/tags")
            response.raise_for_status()
            installed = {m["name"] for m in response.json()["models"]}
    except (httpx.HTTPError, ValueError, KeyError, TypeError) as error:
        logger.info("ollama is not reachable: %s", type(error).__name__)
        return False
    return {settings.ollama_model, f"{settings.ollama_model}:latest"} & installed != set()


async def warm_up(settings: Settings, instructions: str) -> None:
    """Load the local model and let it read its instructions, before the first question.

    Both are slow the first time on a computer without a graphics card, and both are kept.
    """
    if settings.ai_provider != "ollama":
        return
    body = {
        "model": settings.ollama_model,
        "messages": [{"role": "system", "content": instructions}, {"role": "user", "content": "-"}],
        "think": False,
        "stream": False,
        "keep_alive": KEEP_LOADED,
        # Another context size would load the model a second time.
        "options": {"num_ctx": CONTEXT_TOKENS, "num_predict": 1, "temperature": 0},
    }
    try:
        async with httpx.AsyncClient(timeout=WARM_UP_TIMEOUT_SECONDS) as client:
            await client.post(f"{settings.ollama_base_url}/api/chat", json=body)
    except httpx.HTTPError as error:
        logger.info("ollama could not load the model: %s", type(error).__name__)
