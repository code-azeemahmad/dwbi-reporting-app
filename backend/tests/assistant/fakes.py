"""A model that answers from a script, so that tests decide what it gets wrong."""

from collections.abc import Sequence
from typing import Any

from pydantic import BaseModel

from app.assistant.llm import Message, UnreadableAnswerError

BLANK = {"task": "figure", "measure": "issues", "split_by": "none", "then_by": "none"}
BLANK |= {"room_type": "none", "category": "none", "priority": "none", "department": "none"}


class ScriptedFiller:
    """Gives the next answer each time; the last one is repeated. None is unreadable."""

    def __init__(self, *answers: dict[str, Any] | None) -> None:
        self._answers = list(answers)
        self.asked: list[list[Message]] = []

    async def fill[F: BaseModel](self, form: type[F], messages: Sequence[Message]) -> F:
        self.asked.append(list(messages))
        answer = self._answers.pop(0) if len(self._answers) > 1 else self._answers[0]
        if answer is None:
            raise UnreadableAnswerError
        return form.model_validate(BLANK | answer)

    @property
    def last_question(self) -> str:
        return self.asked[-1][-1][1]
