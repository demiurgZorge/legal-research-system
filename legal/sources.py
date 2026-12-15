"""Реестр нормативных источников и профилей структуры LegalNavigator.

ACTIVE_SOURCE задаёт только источник по умолчанию для старых вызовов агента.
Инструменты навигации могут работать с любым источником из SOURCES.
"""
from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

@dataclass(frozen=True)
class LegalSource:
    id: str
    name: str
    article_part_level: str


SOURCES: dict[str, LegalSource] = {
    "gk": LegalSource("gk", "Гражданский кодекс", "p"),
    "gpk": LegalSource("gpk", "Кодекс гражданского судопроизводства", "p"),
    "tk": LegalSource("tk", "Трудовой кодекс", "p"),
    "nk": LegalSource("nk", "Налоговый кодекс", "a"),
    "uk": LegalSource("uk", "Уголовный кодекс", "a"),
    "upk": LegalSource("upk", "Уголовно-процессуальный кодекс", "p"),
    "bk": LegalSource("bk", "Банковский кодекс", "a"),
    "zhk": LegalSource("zhk", "Жилищный кодекс", "a"),
    "sk": LegalSource("sk", "Кодекс о браке и семье", "p"),
    "ak": LegalSource("ak", "Кодекс об административных правонарушениях", "a"),
}


def validate_registry(sources: Mapping[str, LegalSource]) -> None:
    """Проверить согласованность ключей и объектов при передаче в tools."""
    if not isinstance(sources, Mapping) or not sources:
        raise ValueError("Реестр источников должен быть непустым отображением")
    for source_id, source in sources.items():
        if not isinstance(source_id, str) or re.fullmatch(r"[a-z][a-z0-9_]*", source_id) is None:
            raise ValueError(f"Некорректный идентификатор источника: {source_id!r}")
        if (
            not isinstance(source, LegalSource)
            or source.id != source_id
            or not isinstance(source.name, str)
            or not source.name.strip()
            or not isinstance(source.article_part_level, str)
            or re.fullmatch(r"[a-z][a-z0-9_]*", source.article_part_level) is None
        ):
            raise ValueError(f"Некорректное описание источника: {source_id!r}")


def get_source(
    source_id: str,
    sources: Mapping[str, LegalSource] | None = None,
) -> LegalSource:
    """Найти источник по точному ID или отклонить неизвестный ID."""
    registry = SOURCES if sources is None else sources
    if not isinstance(source_id, str) or source_id not in registry:
        raise ValueError(f"Неизвестный идентификатор источника: {source_id!r}")
    return registry[source_id]


def source_from_node_id(
    node_id: str,
    sources: Mapping[str, LegalSource] | None = None,
) -> LegalSource:
    """Определить источник по Neo4j-ID вида 'gk:art-196'."""
    if not isinstance(node_id, str) or ":" not in node_id:
        raise ValueError(f"Некорректный ID узла: {node_id!r}")
    prefix, local_id = node_id.split(":", 1)
    if not local_id:
        raise ValueError(f"Некорректный ID узла: {node_id!r}")
    return get_source(prefix, sources)

ACTIVE_SOURCE = get_source("gk")
