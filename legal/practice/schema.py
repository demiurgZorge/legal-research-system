"""Контракт одного вручную подготовленного источника судебной практики."""

from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from ..sources import SOURCES

Key = Annotated[str, Field(pattern=r"^[a-z0-9][a-z0-9_-]{0,63}$")]
Text = Annotated[str, Field(min_length=1, max_length=1500)]
Node = Annotated[
    str,
    Field(
        pattern=r"^[a-z]+:art-[0-9]+([.^][0-9]+)*(:[a-z]+-[0-9]+([.^][0-9]+)*)*$", max_length=150
    ),
]


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Excerpt(StrictModel):
    locator: Text
    quote: str = Field(min_length=1, max_length=4000)


class Position(StrictModel):
    id: Key
    question: Text
    conclusion: Text
    conditions: list[Text]
    facts: list[Text]
    court_error: Text | None
    outcome: Text | None
    queries: list[Text] = Field(max_length=6)
    nodes: list[Node]
    references: list[Text]
    excerpts: list[Excerpt] = Field(min_length=1, max_length=8)

    def passages(self):
        texts = [self.question, self.conclusion, *self.queries]
        for items in (self.conditions, self.facts):
            if items:
                texts.append(" ".join(items))
        if self.court_error:
            texts.append(self.court_error)
        return list(dict.fromkeys(texts))


class Document(StrictModel):
    version: Literal["practice-1"]
    id: Key
    kind: Literal["review", "plenum", "decision", "presidium"]
    title: Text
    source: Text
    year: int = Field(ge=1900, le=2100)
    category: Text
    coverage: Literal["full", "partial"]
    positions: list[Position] = Field(min_length=1, max_length=500)

    @model_validator(mode="after")
    def distinct_ids(self):
        ids = [p.id for p in self.positions]
        if len(set(ids)) != len(ids):
            raise ValueError("Повторяется id позиции")
        return self

    @property
    def nodes(self):
        return sorted({node for p in self.positions for node in p.nodes})


def parse(data):
    try:
        doc = Document.model_validate(data)
    except ValidationError as exc:
        error = exc.errors()[0]
        field = ".".join(map(str, error["loc"])) or "документ"
        raise ValueError(f"Проверьте поле {field} · {error['msg']}") from exc
    for node in doc.nodes:
        if node.split(":")[0] not in SOURCES:
            raise ValueError(f"Неизвестный кодекс в {node}. Укажите ссылку в references.")
    return doc
