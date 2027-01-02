"""The agent that turns a spoken report into a filled-in form, as a LangGraph graph (ADR-026).

    read --> write --> check --> END
      |        ^         |
      |        +-again --+   at most once, then the reporter's own words are used
      +--> END               without a model (places and category by name), or when
                             only a place was named

"read" finds the place and the type of problem by name. The model only writes the title and the
description, and suggests a category and a priority. Nothing is saved: the reporter checks the
form and submits it.
"""

import logging
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from functools import cache
from typing import Any, TypedDict

from pydantic import BaseModel

from app.assistant.llm import AssistantUnavailableError, FormFiller, UnreadableAnswerError
from app.assistant.names import NameIndex, of_kind
from app.assistant.places import Location, Place, locate
from app.assistant.report_form import (
    CategoryInfo,
    Written,
    finished,
    form_type,
    instructions,
    messages,
    own_words,
    says_what_is_wrong,
    what_is_wrong,
)
from app.assistant.report_words import gloss, has_urdu
from app.assistant.text import words

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 2


@dataclass(frozen=True)
class Tools:
    filler: FormFiller | None
    index: NameIndex
    places: dict[str, Place]
    categories: tuple[CategoryInfo, ...]


class State(TypedDict, total=False):
    said: str
    meaning: str  # the same with Urdu words in English, as far as they are known
    location: Location
    category: CategoryInfo | None
    attempts: int
    filled: BaseModel | None
    problem: str | None
    written: Written | None  # None: nobody said what is wrong
    by_model: bool


def _read(state: State, tools: Tools) -> State:
    meaning = gloss(state["said"])
    matches = tools.index.find(meaning)
    named = of_kind(matches, "category")
    by_id = {c.id: c for c in tools.categories}
    category = by_id[named[0].id] if len(named) == 1 else None
    return {
        "meaning": meaning,
        "location": locate(meaning, matches, tools.places),
        "category": category,
        # Used unless a model writes something better.
        "written": own_words(state["said"], category)
        if says_what_is_wrong(meaning, matches)
        else None,
        "by_model": False,
        "attempts": 0,
    }


async def _write(state: State, tools: Tools) -> State:
    assert tools.filler is not None  # noqa: S101 - the graph comes here only with a model
    attempts = state["attempts"] + 1
    form = form_type(tuple(c.name for c in tools.categories))
    asked = messages(
        instructions(tools.categories), state["said"], state["meaning"], state.get("problem")
    )
    try:
        return {"filled": await tools.filler.fill(form, asked), "attempts": attempts}
    except UnreadableAnswerError:
        return {"filled": None, "attempts": attempts}
    except AssistantUnavailableError:
        return {"filled": None, "attempts": MAX_ATTEMPTS}


def _check(state: State, tools: Tools) -> State:
    form = state.get("filled")
    if form is None:
        return {"problem": "Fill in every field."}
    chosen = next(c for c in tools.categories if c.name == form.category)  # type: ignore[attr-defined]
    category = state["category"] or chosen  # a type that was said wins
    about = set(words(f"{category.name} {category.description or ''}"))
    problem = what_is_wrong(
        form, state["meaning"], about, translated=has_urdu(state["said"])
    ) or _other_place(form, state, tools)
    if problem:
        # The type and the priority can be right although the text is not.
        own = own_words(state["said"], state["category"], form.priority)  # type: ignore[attr-defined]
        return {"problem": problem, "written": replace(own, category=category.id)}
    return {
        "problem": None,
        "by_model": True,
        "written": finished(form, state["said"], category.id),
    }


def _other_place(form: BaseModel, state: State, tools: Tools) -> str | None:
    """A place in the text that nobody mentioned would send the repair team elsewhere."""
    kinds = ("room", "building", "floor")

    def places_in(text: str) -> set[str]:
        return {m.name.label for m in tools.index.find(text) if m.name.kind in kinds}

    text = f"{form.title} {form.description}"  # type: ignore[attr-defined]
    extra = places_in(text) - places_in(state["meaning"])
    return "Do not name a place that was not said." if extra else None


def _after_check(state: State) -> str:
    return "write" if state["problem"] and state["attempts"] < MAX_ATTEMPTS else "__end__"


@cache
def _graph() -> Any:
    from langgraph.graph import END, START, StateGraph
    from langgraph.runtime import Runtime

    def node(step: Callable[[State, Tools], Any]) -> Callable:
        async def run(state: State, runtime: Runtime[Tools]) -> State:
            result = step(state, runtime.context)
            return await result if isinstance(result, Awaitable) else result

        return run

    def after_read(state: State, runtime: Runtime[Tools]) -> str:
        return "write" if runtime.context.filler and state["written"] else END

    graph = StateGraph(State, context_schema=Tools)
    for name, step in {"read": _read, "write": _write, "check": _check}.items():
        graph.add_node(name, node(step))
    graph.add_edge(START, "read")
    graph.add_conditional_edges("read", after_read, ["write", END])
    graph.add_edge("write", "check")
    graph.add_conditional_edges("check", _after_check, ["write", END])
    return graph.compile()


@dataclass(frozen=True)
class Draft:
    location: Location
    written: Written | None
    by_model: bool


async def draft(tools: Tools, said: str) -> Draft:
    from langsmith import tracing_context

    with tracing_context(enabled=False):  # reports are not sent to LangSmith
        final = await _graph().ainvoke({"said": said}, context=tools)
    # Counts only: what was said is not logged.
    logger.info("report draft: by_model=%s tries=%s", final["by_model"], final["attempts"])
    return Draft(final["location"], final["written"], final["by_model"])
