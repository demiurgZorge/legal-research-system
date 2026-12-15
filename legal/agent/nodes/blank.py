"""Однозначная команда создания файла не требует юридического исследования."""

import re

from ...context.monitor import local_step
from ...drafts.blank import BlankDraft

COMMAND = re.compile(
    r"(?:пожалуйста[, ]+)?(?:создай(?:те)?|создать|сделай(?:те)?|подготовь(?:те)?)"
    r"(?:,?\s+пожалуйста,?)?\s+(?:пустой|пустую)\s+"
    r"(?:(?:документ|файл|таблицу|книгу|черновик)(?:\s+(?:word|excel|pdf|txt))?\s+)?"
    r"(?:(?:с\s+(?:именем|названием)|под\s+(?:именем|названием))\s+)?"
    r"[:\s]*[\"«“„']?(?P<name>[^\"«»“”„'\r\n]+?\.(?:docx|xlsx|pdf|txt))[\"»”“']?[.!]?",
    re.IGNORECASE,
)


def blank_filename(question):
    match = COMMAND.fullmatch(question.strip())
    if not match:
        return None
    name = match["name"]
    # Не превращаем составное поручение в один файл.
    if re.search(
        r"\.(docx|xlsx|pdf|txt)\b|\sи\s+(?:создай|проверь|найди|заполни)",
        name.rsplit(".", 1)[0],
        re.I,
    ):
        return None
    return BlankDraft(filename=name).filename


def create_blank(state):
    spec = BlankDraft(filename=state["blank_filename"])
    result = state["batch"].create("create_blank_draft", spec)
    local_step('Создание пустого файла',spec.model_dump(),result)
    event = dict(
        tool="create_blank_draft", args=spec.model_dump(), status=result["status"], output=result
    )
    return dict(
        queries=[],
        candidates=[],
        selected=[],
        evidence=[],
        claims=[],
        unknowns=[],
        facts={},
        status="blank_file",
        stop="completed",
        _events=[event],
    )
