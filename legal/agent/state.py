from typing import TypedDict


class ResearchState(TypedDict, total=False):
    dialog: str
    materials: dict
    request: dict
    code: str | None
    scope: list[str]
    facts: dict
    queries: list[str]
    candidates: list[dict]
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
