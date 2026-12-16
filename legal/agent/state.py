from typing import TypedDict

from ..drafts.batch import DraftBatch


class ResearchState(TypedDict, total=False):
    special: dict | None
    special_result: dict
    blank_filename: str | None
    batch: DraftBatch
    dialog: str
    materials: dict
    request: dict
    code: str | None
    scope: list[str]
    facts: dict
    queries: list[str]
    candidates: list[dict]
    practice: list[dict]
    selected: list[str]
    evidence: list[dict]
    messages: list[dict]
    pending: list[dict]
    seen: list[str]
    steps: int
    stop: str
    note: str
    claims: list[dict]
    unknowns: list[str]
    status: str
    trace: list[dict]
