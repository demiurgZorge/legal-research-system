"""Чтение графа, заголовков и текста нормативных источников."""
from __future__ import annotations

import json
import logging
import re
from typing import Any, Literal

from . import cypher
from .sources import (
    LegalSource, SOURCES, get_source, source_from_node_id,
    ACTIVE_SOURCE,
)




LOG = logging.getLogger(__name__)

# ACTIVE_SOURCE используется только как источник по умолчанию для старых вызовов.
# Для узлов с явным ID источник определяется по его префиксу; инструменты
# табличных приложений пока остаются специализированными для НК.


def _result(**data: Any) -> str:
    """Все инструменты возвращают строку с одним JSON-объектом."""
    return json.dumps(data, ensure_ascii=False, default=str)


def _bounded_limit(limit: int, upper: int = 200) -> int:
    """Не разрешать LLM считывать бесконечные наборы узлов."""
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("limit должен быть целым числом >= 1")
    return min(limit, upper)


def _article_id(number_or_text: str, source_id: str = ACTIVE_SOURCE.id) -> str | None:
    """Преобразовать номер статьи в Neo4j-ID выбранного источника."""
    m = re.fullmatch(
        r"\s*(?:(?:статья|ст\.)\s*)?(\d+(?:[.^]\d+)?)\s*\.?\s*",
        number_or_text,
        flags=re.IGNORECASE,
    )
    return f"{source_id}:art-{m.group(1)}" if m else None


# Небольшой словарный поиск без embeddings: типовые русские окончания.
# Это эвристика для навигации, не полноценный морфологический анализатор.
_RU_ENDINGS = (
    "иями", "ями", "ами", "остью", "ей", "ий", "ый", "ой",
    "ого", "его", "ому", "ему", "ыми", "ими", "ых", "их", "ие",
    "ые", "ая", "яя", "ое", "ее", "ую", "юю", "ам", "ям", "ах",
    "ях", "ов", "ев", "ом", "ем", "ою", "ею", "ия", "иям",
    "ы", "и", "а", "я", "о", "е", "у", "ю", "ь",
)
_SEARCH_STOP_WORDS = {
    "найти", "найди", "покажи", "покажите", "какие", "какой", "какая",
    "где", "есть", "это", "статья", "статьи", "статей", "статью",
    "глава", "главы", "раздел", "разделы", "регулируют", "регулирует",
    "устанавливает", "установлены", "нужны", "мне", "по", "о", "об",
    "в", "на", "из", "и", "или", "для", "с", "со", "к", "ко",
    "гк", "рб", "кодекса", "кодекс", "гражданского",
}


def _tokens(text: str) -> list[str]:
    return re.findall(r"[а-яёa-z0-9]+", text.casefold().replace("ё", "е"))


def _stem_ru(word: str) -> str:
    """Мягкое сокращение падежных окончаний: защита/защиты -> защит."""
    if len(word) < 5 or not re.fullmatch(r"[а-я]+", word):
        return word
    for suffix in sorted(_RU_ENDINGS, key=len, reverse=True):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[:-len(suffix)]
    return word


def _word_score(wanted: str, candidate: str) -> float:
    if wanted == candidate:
        return 1.0
    a, b = _stem_ru(wanted), _stem_ru(candidate)
    if a == b:
        return 0.95
    # Самозащита и защита имеют общий компонент, но не синонимы.
    if len(a) >= 5 and len(b) >= 5 and (a in b or b in a):
        return 0.65
    return 0.0


def _text_hits(query_words: list[str], title: str) -> tuple[float, int]:
    words = _tokens(title)
    matches = [max((_word_score(q, w) for w in words), default=0.0) for q in query_words]
    return sum(matches), sum(1 for x in matches if x >= 0.8)


def _run(tool_name: str, action) -> str:
    try:
        return action()
    except Exception as exc:
        LOG.exception("Ошибка инструмента %s", tool_name)
        return _result(
            status="ERROR", tool=tool_name, error_type=type(exc).__name__
        )


class Navigation:
    """Общие методы для веб-клиента и агента. Экземпляр живёт до остановки сервера."""
    def __init__(self, graph, index):
        self.graph = graph
        self.index = index
        self.article_catalogs = {}

    def titles(self, ids):
        """Заголовки статей одним запросом, включая статьи для вложенных пунктов."""
        keys = set()
        for node_id in ids:
            key = ':'.join(node_id.split(':')[:2])
            if ':art-' in key and key.split(':')[0] in SOURCES:
                keys.add(key)
        if not keys:
            return {}
        rows = self.graph.execute_query(cypher.BY_NUMBER, {'article_ids': sorted(keys)})
        return {row['id']: row['title'] for row in rows if row['title'] != row['id']}

    def _graph_node(self, node_id: str, source: LegalSource | None = None) -> dict[str, Any] | None:
        """Получить узел, его путь и текстовые части по профилю источника.

        Для ГК/ГПК/ТК профиль обычно задаёт level='p', для НК — level='a'.
        Обход выполняется одним запросом; ID источника и уровень частей передаются
        параметрами, а не встраиваются в Cypher.
        """
        legal_source = source or source_from_node_id(node_id, SOURCES)
        rows = self.graph.execute_query(
            cypher.NODE,
            {
                "id": node_id,
                "source_prefix": f"{legal_source.id}:",
                "part_level": legal_source.article_part_level,
            },
        )
        return rows[0] if rows else None

    def get_toc(self,
        source_id: str = ACTIVE_SOURCE.id,
        depth: Literal["section", "subsection", "chapter"] = "chapter",
    ) -> str:
        """Оглавление выбранного нормативного источника.

        source_id — точный ID из LegalSources (например, 'gk' или 'nk').
        Если источник не указан, используется ACTIVE_SOURCE (сейчас ГК).
        depth='chapter' (по умолчанию) возвращает все разделы, подразделы и главы.
        """

        def action():
            try:
                source = get_source(source_id, SOURCES)
            except ValueError as exc:
                return _result(
                    status="INVALID_SOURCE",
                    tool="get_toc",
                    source_id=source_id,
                    message=str(exc),
                )

            max_level = {"section": 0, "subsection": 1, "chapter": 2}.get(depth)
            if max_level is None:
                raise ValueError("depth: section/subsection/chapter")

            # Выбираем только структурные узлы выбранного источника и родителей.
            # Префикс передаётся параметром, а не встраивается в Cypher.
            rows = self.graph.execute_query(
                cypher.OUTLINE,
                {"source_prefix": f"{source.id}:"},
            )
            if not rows:
                return _result(status="ERROR", tool="get_toc",
                               error_type="EMPTY_OR_INCOMPATIBLE_GRAPH",
                               diagnostic="Нет узлов sec/subsec/ch в Neo4j")

            return self._assemble_outline(rows, max_level)

        return _run("get_toc", action)

    def list_children(self,
        node_id: str | None = None,
        limit: int = 200,
        source_id: str = ACTIVE_SOURCE.id,
    ) -> str:
        """Дочерние узлы CONTAINS.

        Для обычного узла источник определяется по node_id. Для корневого
        вызова (node_id=None/'None'/'null') источник задаётся через source_id.
        """

        def action():
            size = _bounded_limit(limit)
            # Малые локальные модели иногда передают текст "None" вместо JSON null.
            root_request = node_id is None or (
                isinstance(node_id, str)
                and node_id.strip().casefold() in {"none", "null", "", "root"}
            )
            try:
                legal_source = (
                    get_source(source_id, SOURCES)
                    if root_request
                    else source_from_node_id(node_id, SOURCES)
                )
            except ValueError as exc:
                return _result(
                    status="INVALID_SOURCE", tool="list_children",
                    source_id=source_id if root_request else None,
                    node_id=None if root_request else node_id,
                    message=str(exc),
                )

            source_prefix = f"{legal_source.id}:"
            if root_request:
                rows = self.graph.execute_query(
                    cypher.ROOTS,
                    {"source_prefix": source_prefix, "limit": size},
                )
                if not rows:
                    # Если секции вложены в документ-корень, всё равно показываем их.
                    rows = self.graph.execute_query(
                        cypher.SECTIONS,
                        {"source_prefix": source_prefix, "limit": size},
                    )
                if not rows:
                    counts = self.graph.execute_query(
                        cypher.COUNTS,
                        {"source_prefix": source_prefix},
                    )
                    cnt = counts[0] if counts else {"nodes": 0, "articles": 0}
                    return _result(
                        status="ERROR", tool="list_children",
                        error_type="EMPTY_OR_INCOMPATIBLE_GRAPH",
                        diagnostic=f"В Neo4j нет разделов level='sec' для источника {legal_source.id}",
                        counts=cnt,
                    )
            else:
                rows = self.graph.execute_query(
                    cypher.CHILDREN,
                    {"id": node_id, "source_prefix": source_prefix, "limit": size},
                )
                if not rows and self._graph_node(node_id, legal_source) is None:
                    return _result(status="NOT_FOUND", requested_id=node_id)
            return _result(status="ok", children=rows, source_id=legal_source.id)

        return _run("list_children", action)

    def get_node(self, node_id: str) -> str:
        """Метаданные узла Neo4j по ID, включая путь от раздела до узла."""

        def action():
            try:
                source = source_from_node_id(node_id, SOURCES)
            except ValueError as exc:
                return _result(status="INVALID_SOURCE", node_id=node_id, message=str(exc))
            node = self._graph_node(node_id, source)
            if node is None:
                return _result(status="NOT_FOUND", requested_id=node_id)
            return _result(status="ok", node={
                "id": node["id"], "name": node["name"],
                "level": node["level"], "path": node["path"],
            })

        return _run("get_node", action)

    def get_text(self, node_id: str) -> str:
        """Исходный текст по ID: сначала точный индекс PostgreSQL, затем Neo4j."""

        def action():
            try:
                legal_source = source_from_node_id(node_id, SOURCES)
            except ValueError as exc:
                return _result(status="INVALID_SOURCE", node_id=node_id, message=str(exc))

            # Используем PostgreSQL только если в существующем индексе есть
            # точная запись; для остальных источников и узлов читаем Neo4j.
            pg_row = self.index.texts([node_id]).get(node_id)
            if pg_row and pg_row.get("text"):
                return _result(status="ok", node_id=node_id,
                               path=pg_row.get("path"), text=pg_row["text"])

            node = self._graph_node(node_id, legal_source)
            if node is None:
                return _result(status="NOT_FOUND", requested_id=node_id)

            # Если текст статьи разбит на профильные части (p для ГК/ГПК/ТК,
            # a для НК), собираем их в порядке связей CONTAINS.
            parts = node.get("parts") or []
            if node.get("level") == "art" and parts:
                pg_parts = self.index.texts([part["id"] for part in parts])
                fragments = []
                for part in parts:
                    pg_part = pg_parts.get(part["id"], {})
                    part_text = pg_part.get("text") or part.get("content")
                    if part_text:
                        fragments.append(
                            f"{part.get('name') or part['id']} [id: {part['id']}]\n{part_text}"
                        )
                if fragments:
                    return _result(status="ok", node_id=node_id,
                                   path=node["path"], text="\n\n".join(fragments))

            if node.get("content"):
                return _result(status="ok", node_id=node_id,
                               path=node["path"], text=node["content"])
            return _result(status="NOT_FOUND", requested_id=node_id)

        return _run("get_text", action)

    def get_references(self,
            node_id: str,
            direction: Literal["out", "in", "both"] = "out",
            limit: int = 50,
    ) -> str:
        """Связи REFERENCES для узла; out — исходящие, in — входящие."""

        def action():
            size = _bounded_limit(limit)
            if direction not in ("out", "in", "both"):
                raise ValueError("direction: out/in/both")
            try:
                source = source_from_node_id(node_id, SOURCES)
            except ValueError as exc:
                return _result(status="INVALID_SOURCE", node_id=node_id, message=str(exc))
            if self._graph_node(node_id, source) is None:
                return _result(status="NOT_FOUND", requested_id=node_id)

            results: list[dict[str, str]] = []
            if direction in ("out", "both"):
                results += self.graph.execute_query(
                    cypher.REFERENCES_OUT, {"id": node_id, "limit": size},
                )
            if direction in ("in", "both"):
                results += self.graph.execute_query(
                    cypher.REFERENCES_IN, {"id": node_id, "limit": size},
                )
            seen: set[tuple[str, str]] = set()
            refs = []
            for row in results:
                key = (row["source_id"], row["target_id"])
                if key not in seen:
                    seen.add(key)
                    refs.append({"source_id": key[0], "target_id": key[1]})
                if len(refs) >= size:
                    break
            return _result(status="ok", references=refs)

        return _run("get_references", action)

    def find_articles(self,
        query: str,
        limit: int = 10,
        sources: list[str] | None = None,
        titles_only: bool = False,
    ) -> str:
        """Найти статьи по номеру или названию.

        sources — список ID источников из LegalSources, например ['gk', 'nk'].
        Если sources не передан, используются источники, заданные при buildTools;
        по умолчанию — один ACTIVE_SOURCE для обратной совместимости.
        Поиск по номеру выполняется во всех выбранных источниках.
        """

        def action():
            size = _bounded_limit(limit)
            normalized = query.strip()
            if not normalized:
                raise ValueError("пустой запрос")

            if sources is None:
                requested_ids = list(SOURCES)
            elif isinstance(sources, (list, tuple)) and sources:
                requested_ids = list(dict.fromkeys(sources))
            else:
                return _result(
                    status="INVALID_ARGUMENT", tool="find_articles",
                    message="sources должен быть непустым списком ID источников",
                )

            try:
                selected_sources = [
                    get_source(source_id, SOURCES)
                    for source_id in requested_ids
                ]
            except ValueError as exc:
                return _result(
                    status="INVALID_SOURCE", tool="find_articles",
                    sources=requested_ids, message=str(exc),
                )

            # Числовой запрос ищет одинаковый номер статьи в каждом выбранном кодексе.
            number_ids = [
                article_id
                for source in selected_sources
                if (article_id := _article_id(normalized, source.id)) is not None
            ]
            if number_ids:
                rows = self.graph.execute_query(
                    cypher.BY_NUMBER,
                    {"article_ids": number_ids},
                )
                return (
                    _result(status="ok", articles=rows)
                    if rows else _result(status="NOT_FOUND", query=query, sources=requested_ids)
                )

            article_catalog = self._catalog(selected_sources)
            if not article_catalog:
                return _result(
                    status="ERROR", tool="find_articles",
                    error_type="NO_ARTICLES_IN_GRAPH",
                    diagnostic="В Neo4j не найдены статьи выбранных источников",
                    sources=requested_ids,
                )

            query_words = [w for w in _tokens(normalized)
                           if w not in _SEARCH_STOP_WORDS]
            if not query_words:
                return _result(status="NOT_FOUND", query=query,
                               reason="Слишком общий запрос: нет предметных слов")

            if titles_only:
                article_catalog = [dict(row, chapters=[]) for row in article_catalog]
            results = self._score(article_catalog, query_words)
            if not results and not titles_only:
                source_prefixes = [f"{source.id}:" for source in selected_sources]
                find_by_text = self.graph.execute_query(
                    cypher.CONTENT,
                    {"source_prefixes": source_prefixes, "query_words": query_words},
                )
                for row in find_by_text:
                    results.append((1.0, 1.0, row["id"], row["title"]))

            results.sort(key=lambda item: (-item[0], -item[1], item[2]))
            articles = [{"id": item[2], "title": item[3]}
                        for item in results[:size]]
            return (
                _result(status="ok", articles=articles)
                if articles else _result(status="NOT_FOUND", query=query, sources=requested_ids)
            )

        return _run("find_articles", action)

    @staticmethod
    def _assemble_outline(rows, max_level):
        ranks = {"sec": 0, "subsec": 1, "ch": 2}
        allowed_rows = [r for r in rows if ranks.get(r["level"], 99) <= max_level]
        sections = [r for r in allowed_rows if r["level"] == "sec"]
        if not sections:
            return _result(status="ERROR", tool="get_toc",
                           error_type="NO_SECTIONS",
                           diagnostic="Не найдены разделы (level=sec)")

        def sort_key(row: dict[str, Any]):
            # n.order может повторяться между главами. Номер из ID даёт
            # устойчивый порядок при совпадении order.
            match = re.search(r"(\d+)(?:\^(\d+))?$", str(row["id"]))
            number = (int(match.group(1)), int(match.group(2) or 0)) if match else (0, 0)
            return (row.get("sort_order") or 0, number, str(row["id"]))

        by_id = {}
        for row in allowed_rows:
            by_id[row["id"]] = {
                "id": row["id"], "name": row["name"],
                "level": row["level"], "children": [],
            }
        unlinked = []
        for row in sorted(allowed_rows, key=sort_key):
            if row["level"] == "sec":
                continue
            parent = by_id.get(row.get("parent_id"))
            if parent is None:
                unlinked.append(by_id[row["id"]])
            else:
                parent["children"].append(by_id[row["id"]])
        toc = [by_id[row["id"]] for row in sorted(sections, key=sort_key)]
        if unlinked:
            # Не теряем главы со сломанными родительскими связями.
            # Это диагностическая информация, а не ложная иерархия.
            return _result(status="ok", toc=toc,
                           counts={level: sum(r["level"] == level for r in allowed_rows)
                                   for level in ("sec", "subsec", "ch")},
                           unlinked=unlinked,
                           warning="Некоторые структурные узлы не связаны с разделами")
        return _result(status="ok", toc=toc,
                       counts={level: sum(r["level"] == level for r in allowed_rows)
                               for level in ("sec", "subsec", "ch")})

    def _catalog(self, selected_sources):
        article_catalog: list[dict[str, Any]] = []
        for source in selected_sources:
            if source.id not in self.article_catalogs:
                self.article_catalogs[source.id] = self.graph.execute_query(
                    cypher.CATALOG,
                    {"source_prefix": f"{source.id}:"},
                )
            article_catalog.extend(self.article_catalogs[source.id])
        return article_catalog

    @staticmethod
    def _score(article_catalog, query_words):
        results = []
        for row in article_catalog:
            direct_score, direct_count = _text_hits(query_words, row["title"])
            chapters = row.get("chapters") or []
            chapter_score = max((_text_hits(query_words, ch)[0]
                                 for ch in chapters), default=0.0)
            # У названия статьи приоритет над совпадением по заголовку главы.
            score = direct_score + 0.18 * chapter_score
            if direct_count == len(query_words):
                score += 1.5
            if score < 0.5:
                continue
            results.append((score, direct_score, row["id"], row["title"]))
        return results
