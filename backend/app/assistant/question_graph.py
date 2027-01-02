"""The agent that answers a question, as a LangGraph graph (ADR-025).

    read --> narrow --> understand --> check --> look up --> END
                |            ^           |  ^
                |            +-try again-+  |   at most twice, then the reader is told why not
                +------ nothing left open --+

Only "understand" uses a language model, and all it can do is choose names from a form.
"""

import logging
import re
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import date
from functools import cache
from typing import Any, TypedDict

from pydantic import BaseModel

from app.analytics.semantic_model import DIMENSIONS
from app.assistant.choices import (
    asks_for_lowest,
    asks_what_exists,
    choices_for,
    has_subject,
    mentions_measure,
    unused_words,
    without_names,
)
from app.assistant.llm import FormFiller, UnreadableAnswerError
from app.assistant.look_up import (
    COUNTED_NOW,
    MAX_LOOK_UPS,
    LookUp,
    Reading,
    TooManyLookUpsError,
    carried_over,
    counted_members,
    impossible,
    look_ups,
    not_in_the_data,
)
from app.assistant.names import NameIndex
from app.assistant.periods import Period, find_period
from app.assistant.question_form import (
    MEANINGS,
    NONE,
    Choices,
    Example,
    complete,
    form_type,
    messages,
)
from app.assistant.refusals import why_not
from app.assistant.states import StateName, find_state
from app.assistant.text import is_english, plain
from app.assistant.urdu import in_english
from app.schemas.assistant import AnswerPart, AskResponse

logger = logging.getLogger(__name__)

MAX_ATTEMPTS = 3
UNCLEAR = (
    "I am not sure what you mean. Try naming what to count and how to compare it, for example"
    ' "How many issues were reported in each building this year?"'
)
UNSUPPORTED = (
    "I can answer questions about rooms, reported issues, repairs and their costs. "
    "I have no data for this one."
)
STATE_NOT_POSSIBLE = (
    "I can count and list issues in one state, such as rejected or in progress, but not compare"
    ' them or add up their costs. To compare, try "issues by status".'
)
OTHER_DEPARTMENT = "You can only ask about your own department."
_FOLLOW_UP = re.compile(
    r"^\s*(and|what about|how about|only|just|same|now|then|aur)\b|^\s*اور", re.I
)


END_HERE = "__end__"  # LangGraph's END, which is imported late
# Measures that the live list can count for one state, and measures whose own words sound like one.
_LISTED = {"issues", "open", "delayed"}
_NAMES_STATES = {m for m in MEANINGS if m.startswith("days_") or m.endswith("_pct")} | {
    "avg_resolution_days",
    "median_resolution_days",
    "resolved_in_period",
}
_TODAY = COUNTED_NOW | {"rooms"}


@dataclass(frozen=True)
class Tools:
    """What the graph may use for this person. `look_up` enforces what they may see."""

    filler: FormFiller
    # Places, departments and problem types. Nothing else can be asked for.
    index: NameIndex
    admin: bool
    # Departments this person may ask about; None for all.
    departments: frozenset[str] | None
    today: date
    look_up: Callable[[LookUp], Awaitable[AnswerPart]]


class State(TypedDict, total=False):
    question: str
    previous: tuple[str, LookUp] | None
    reading: Reading
    choices: Choices
    follow_up: bool
    keeps_measure: bool
    filled: BaseModel | None
    state: StateName | None
    problem: str | None
    attempts: int
    look_ups: list[LookUp]
    response: AskResponse


def _stop(status: Any, message: str) -> State:
    return {"response": AskResponse(status=status, message=message)}


def _read(state: State, tools: Tools) -> State:
    question = state["question"]
    found = find_period(question, tools.today)
    reading = Reading(
        tools.index.find(question), found and found.period, found.words if found else ""
    )
    if tools.departments is not None:
        asked = {n.id for n in reading.named("department")}
        places = {n.department for k in ("building", "room") for n in reading.named(k)}
        if (asked | (places - {None})) - tools.departments:
            return _stop("not_allowed", OTHER_DEPARTMENT)
    for kind in ("room", "building"):
        names = reading.named(kind)
        if len({n.label for n in names}) == 1 and len(names) > 1:
            return _stop(
                "unclear", f'Several departments have a {kind} "{names[0].label}". Which one?'
            )
    return {"reading": reading, "attempts": 0}


def _as_example(asked: str, look_up: LookUp) -> Example:
    """The question before, as one more example, so that a follow-up makes sense."""
    given = {k: n.label for k in ("room_type", "category", "department") if (n := look_up.limit(k))}
    if priority := look_up.limit("priority"):
        given["priority"] = priority.id
    task = "list_issues" if look_up.task == "list_issues" else "figure"
    given |= {"task": task, "measure": look_up.measure, "split_by": look_up.split_by or NONE}
    return asked, given


def _narrow(state: State, tools: Tools) -> State:
    """What the words decide. A follow-up keeps its measure unless it names another."""
    question, reading = state["question"], state["reading"]
    text = question.lower()
    if reason := why_not(text, without_names(text, reading), reading.period_words, tools.today):
        return _stop("unclear", reason)
    options = choices_for(question, state["reading"], tools.index.names, admin=tools.admin)
    previous = state.get("previous")
    follow_up = bool(previous and _FOLLOW_UP.search(question) and not counted_members(question))
    keeps = follow_up and not mentions_measure(question, reading)
    if previous and keeps:
        options = replace(options, task=("figure",), measure=(previous[1].measure,))
        if is_english(question) and len(options.split_by) == len(DIMENSIONS) + 1:
            options = replace(options, split_by=(NONE,))
    found: State = {"choices": options, "follow_up": follow_up, "keeps_measure": keeps}
    state_asked = find_state(question.lower(), has_period=state["reading"].period is not None)
    if state_asked is None or not set(options.measure) <= _LISTED:
        if state_asked and not set(options.measure) <= _NAMES_STATES:
            return _stop("unclear", STATE_NOT_POSSIBLE)
        return found
    if options.split_by != (NONE,):
        return _stop("unclear", STATE_NOT_POSSIBLE)
    options = replace(options, task=("list_issues",))
    return found | {"choices": options, "state": state_asked}


def _after_narrow(state: State) -> str:
    if "response" in state:
        return END_HERE
    return "understand" if state["choices"].open_fields else "check"


async def _understand(state: State, tools: Tools) -> State:
    options, previous = state["choices"], state.get("previous")
    earlier = _as_example(*previous) if previous else None
    asked = messages(options, state["question"], earlier, state.get("problem"))
    attempts = state["attempts"] + 1
    try:
        return {"filled": await tools.filler.fill(form_type(options), asked), "attempts": attempts}
    except UnreadableAnswerError:
        return {"filled": None, "attempts": attempts}


def _check(state: State, tools: Tools) -> State:
    try:
        return _put_together(state, tools)
    except TooManyLookUpsError:
        return _stop("unclear", f"Please ask about at most {MAX_LOOK_UPS} things at a time.")


def _put_together(state: State, tools: Tools) -> State:
    options, filled = state["choices"], state.get("filled")
    if options.open_fields and filled is None:
        return {"problem": "Fill in every field of the form."}
    question, reading = state["question"], state["reading"]
    form = complete(options, filled)
    found = [
        replace(f, state=state.get("state"), lowest=asks_for_lowest(question))
        for f in look_ups(question, form, reading, tools.index.names)
    ]
    previous = state.get("previous")
    if not state["follow_up"] and not has_subject(question):
        # A small model finds a figure for any question, even "What is the capital of France?"
        kinds = {n.kind for f in found for n in f.limits}
        if not kinds or asks_what_exists(question):
            return {"look_ups": [LookUp("unsupported", found[0].measure)], "problem": None}
        if not kinds & {"category", "room_type"}:
            # Asking the model again would not add what the question leaves out.
            return {"look_ups": [], "problem": "Say what to count.", "attempts": MAX_ATTEMPTS}
    if previous and state["follow_up"]:
        new_measure = not state["keeps_measure"]
        found = [
            one for f in found for one in carried_over(previous[1], f, new_measure=new_measure)
        ]
    if reading.period == Period(tools.today, tools.today, "today"):
        # "How many issues are open today?" means now, not those reported today.
        found = [replace(f, period=None) if f.measure in _TODAY else f for f in found]
    dated = re.search(r"\b(reported|submitted)\b", question.lower()) or (
        state["follow_up"] and previous and previous[1].period
    )
    if reason := not_in_the_data(found[0], by_report_date=bool(dated)):
        return {"look_ups": found} | _stop("unclear", reason)
    return {"look_ups": found, "problem": impossible(found[0], admin=tools.admin)}


def _after_check(state: State) -> str:
    if "response" in state:
        return END_HERE
    if state["problem"]:
        can_retry = state["choices"].open_fields and state["attempts"] < MAX_ATTEMPTS
        return "understand" if can_retry else "give_up"
    return "decline" if state["look_ups"][0].task == "unsupported" else "look_up"


def _give_up(state: State, _: Tools) -> State:
    # Said in so many words, so the reader can be told what does not work.
    decided = state.get("look_ups") and not state["choices"].open_fields
    return _stop("unclear", state["problem"] if decided else UNCLEAR)  # type: ignore[arg-type]


def _decline(state: State, _: Tools) -> State:
    return _stop("unsupported", UNSUPPORTED)


async def _look_up(state: State, tools: Tools) -> State:
    question, reading, found = state["question"], state["reading"], state["look_ups"]
    parts = [await tools.look_up(f) for f in found]
    unused = unused_words(question, reading)
    return {"response": AskResponse(status="answered", parts=parts, unused=unused)}


@cache
def _graph() -> Any:
    """Compiled once. LangGraph is imported here, so the API starts without it."""
    from langgraph.graph import END, START, StateGraph
    from langgraph.runtime import Runtime

    def node(step: Callable[[State, Tools], Any]) -> Callable:
        async def run(state: State, runtime: Runtime[Tools]) -> State:
            result = step(state, runtime.context)
            return await result if isinstance(result, Awaitable) else result

        return run

    graph = StateGraph(State, context_schema=Tools)
    steps = {
        "read": _read,
        "narrow": _narrow,
        "understand": _understand,
        "check": _check,
        "look_up": _look_up,
    }
    steps |= {"give_up": _give_up, "decline": _decline}
    for name, step in steps.items():
        graph.add_node(name, node(step))
    graph.add_edge(START, "read")
    graph.add_conditional_edges(
        "read", lambda s: END if "response" in s else "narrow", ["narrow", END]
    )
    graph.add_conditional_edges("narrow", _after_narrow, ["understand", "check", END])
    graph.add_edge("understand", "check")
    graph.add_conditional_edges(
        "check", _after_check, ["understand", "give_up", "decline", "look_up", END]
    )
    for last in ("give_up", "decline", "look_up"):
        graph.add_edge(last, END)
    return graph.compile()


@dataclass(frozen=True)
class Answered:
    response: AskResponse
    look_ups: tuple[LookUp, ...] = ()


async def answer(tools: Tools, question: str, previous: tuple[str, LookUp] | None) -> Answered:
    asked = {"question": plain(in_english(question)), "previous": previous}
    from langsmith import tracing_context

    # Whatever the server's environment says: questions and answers are not sent to LangSmith.
    with tracing_context(enabled=False):
        final = await _graph().ainvoke(asked, context=tools)
    response: AskResponse = final["response"]
    # Counts only: the question itself is not logged.
    logger.info("assistant: %s after %s attempts", response.status, final.get("attempts", 0))
    found = final.get("look_ups") if response.status == "answered" else None
    return Answered(response, tuple(found or ()))
