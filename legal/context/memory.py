"""Сводка фактических действий и дословные выдержки. Исходное состояние сохраняется."""

import re

from ..jobs.context import limit


def notebook(trace):
    size = limit("memory")
    lines = []
    for stage in reversed(trace):
        if stage["stage"] not in ("tools", "read"):
            continue
        for event in reversed(stage["events"]):
            result = event.get("output")
            if isinstance(result, dict):
                result = (
                    result.get("fragments") or result.get("articles") or result.get("parts") or []
                )
            ids = []
            if isinstance(result, list):
                for item in result[:5]:
                    if isinstance(item, dict):
                        ids.append(
                            str(
                                item.get("point")
                                or item.get("position_id")
                                or item.get("article")
                                or item.get("id")
                                or item.get("label")
                                or ""
                            )[:90]
                        )
            target = event.get("args") or event.get("arguments", "")
            if event["tool"].startswith("create_"):
                target = ""
            line = (
                f"{event['tool']} {str(target)[:120]} → {event['status']} {' '.join(ids)}".strip()
            )
            if size <= 0:
                break
            lines.append(line[:size])
            size -= len(line) + 1
        if size <= 0:
            break
    return list(reversed(lines))


def words(query):
    return set(re.findall(r"\w{3,}", query.casefold()))


def score(text, terms):
    return len(words(text) & terms)


def excerpt(text, size, terms):
    if len(text) <= size:
        return text
    if size < 16:
        return text[:size]
    width = size - 4
    options = range(0, len(text), width)
    pos = max(options, key=lambda p: score(text[p : p + width], terms))
    return (
        ("… " if pos else "") + text[pos : pos + width] + (" …" if pos + width < len(text) else "")
    )


def excerpts(state):
    terms = words(state["request"]["question"])
    items = sorted(
        reversed(state["evidence"]), key=lambda r: score(r["original"], terms), reverse=True
    )
    items = items[: limit("sources")]
    size = limit("excerpts") // max(1, len(items))
    return [[r["point"], excerpt(r["original"], size, terms)] for r in items] if size else []
