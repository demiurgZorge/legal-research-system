from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Query(Input):
    query: str = Field(min_length=1, max_length=500)


class Search(Query):
    source_id: str = ""


class Position(Input):
    position_id: str = Field(min_length=3, max_length=129)


class Node(Input):
    node_id: str = Field(min_length=1, max_length=160)


class Outline(Input):
    source_id: str


class Concept(Outline):
    concept_id: str


class Links(Node):
    direction: Literal["out", "in", "both"] = "out"


class Appendix(Input):
    appendix_number: str


class Rows(Appendix):
    query: str = Field(min_length=1, max_length=200)


class Table(Input):
    table_id: int = Field(gt=0)
    start_row: int = Field(default=0, ge=0)


class FileList(Input):
    offset: int = Field(default=0, ge=0, le=1000000)


class Document(Input):
    document_id: int = Field(gt=0)


class ReadDocument(Document):
    start: int = Field(default=1, ge=1, le=50000)


class FileSearch(Query, FileList):
    document_id: int | None = Field(default=None, gt=0)


class QuoteDocument(Document):
    start: int = Field(ge=1, le=50000, description="Номер первого фрагмента")
    count: int = Field(default=1, ge=1, le=10)


class Trace(Input):
    start_id: str = Field(max_length=80)
    end_id: str = Field(max_length=80)
