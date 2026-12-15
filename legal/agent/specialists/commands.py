"""Прямые команды. Составные вопросы остаются у основного агента."""

import re

from ...sources import SOURCES

ALIASES = {
    "гк": "gk",
    "кгс": "gpk",
    "гпк": "gpk",
    "тк": "tk",
    "нк": "nk",
    "ук": "uk",
    "упк": "upk",
    "бк": "bk",
    "жк": "zhk",
    "кобс": "sk",
    "коап": "ak",
}
ALIASES.update({s.name.casefold(): s.id for s in SOURCES.values()})
ALIASES.update({k: k for k in SOURCES})
CODE = r"(?:" + "|".join(map(re.escape, ALIASES)) + r")"
NUMBER = r"\d+(?:[.^]\d+)?"
ARTICLE = r"(?:стать[ияюе]|ст\.)\s*"
VERB = (
    r"(?:(?:найди|открой|покажи|процитируй|приведи|покажите|процитируйте|найти)\s+)?(?:текст\s+)?"
)
PART = rf"(?:(?:пункт|часть|п\.|ч\.)\s*({NUMBER})\s+)?"
LAW = re.compile(rf"{VERB}{PART}{ARTICLE}({NUMBER})(?:\s+({CODE})(?:\s+рб)?)?", re.I)
PATH = re.compile(
    rf"(?:(?:найди|покажи|построй)\s+)?(?:трассу|трасса|цепочку|путь)(?:\s+ссылок)?\s+(?:от|из)\s+(?:{ARTICLE})?({NUMBER})\s+(?:до|к)\s+(?:{ARTICLE})?({NUMBER})(?:\s+({CODE})(?:\s+рб)?)?",
    re.I,
)
DOC = re.compile(
    rf'{VERB}фрагмент\s*№?\s*(\d+)\s+(?:из\s+)?документа\s*(?:№?\s*(\d+)|[«"]([^»"]+)[»"])', re.I
)


def direct(question, selected):
    text = question.strip().rstrip(".!?").strip()
    doc = DOC.fullmatch(text)
    if doc:
        num, ident, name = doc.groups()
        return dict(
            tool="quote_document",
            args=dict(start=int(num), document_id=int(ident) if ident else None, filename=name),
        )
    path = PATH.fullmatch(text)
    law = LAW.fullmatch(text)
    if not path and not law:
        return None
    first, second, alias = (path or law).groups()
    code = ALIASES.get((alias or "").casefold(), selected)
    if not code or (selected and code != selected):
        return dict(
            tool="clarify", args={}, message="Укажите нужный кодекс или измените выбор в меню."
        )
    if path:
        return dict(
            tool="trace_articles",
            args=dict(start_id=f"{code}:art-{first}", end_id=f"{code}:art-{second}"),
        )
    node = f"{code}:art-{second}"
    if first:
        node += f":{SOURCES[code].article_part_level}-{first}"
    return dict(tool="quote_article", args=dict(node_id=node))
