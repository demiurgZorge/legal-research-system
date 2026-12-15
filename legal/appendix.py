"""Read-only LangChain tools for tables stored from NK appendices.

Expected PostgreSQL schema:
  nk_appendix_tables(
      id, appendix_number, table_number, title, source_url, ...
  )
  nk_appendix_table_versions(
      id, table_id, version_no, content_hash, row_count,
      rows JSONB, raw_html, imported_at, is_current
  )

The JSONB `rows` value is expected to be a list of rows; each row is a list
of cells. A cell may be a string or an object containing `text` (and optional
rowspan/colspan metadata). The tools return plain cell text to the LLM.
"""
from __future__ import annotations

import json
import logging
from typing import Any


from sqlalchemy import text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

LOG = logging.getLogger(__name__)


def _json_result(**payload: Any) -> str:
    return json.dumps(payload, ensure_ascii=False, default=str)


def _bounded_int(value: int, name: str, minimum: int, maximum: int) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{name} должен быть целым числом")
    if value < minimum:
        raise ValueError(f"{name} должен быть не меньше {minimum}")
    return min(value, maximum)


def _cell_text(cell: Any) -> str:
    """Return plain text from a stored JSONB cell."""
    if cell is None:
        return ""
    if isinstance(cell, dict):
        value = cell.get("text")
        if value is None:
            value = cell.get("value")
        if value is None:
            # Do not dump styling metadata into the LLM context.
            value = ""
        return str(value).strip()
    if isinstance(cell, (str, int, float, bool)):
        return str(cell).strip()
    return json.dumps(cell, ensure_ascii=False, default=str)


def _row_cells(row_data: Any) -> list[str]:
    if isinstance(row_data, list):
        return [_cell_text(cell) for cell in row_data]
    if isinstance(row_data, dict):
        # Defensive fallback for a row stored as a dictionary.
        return [_cell_text(value) for value in row_data.values()]
    if row_data is None:
        return []
    return [_cell_text(row_data)]


def build_appendix_tools(engine: Engine) -> list:
    """Build three read-only tools bound to the application's SQLAlchemy engine."""

    def _run(tool_name: str, action) -> str:
        try:
            return action()
        except ValueError as exc:
            return _json_result(status="INVALID_ARGUMENT", tool=tool_name, message=str(exc))
        except Exception as exc:  # return safe diagnostic; full details stay in server log
            LOG.exception("Ошибка инструмента %s", tool_name)
            return _json_result(
                status="ERROR",
                tool=tool_name,
                error_type=type(exc).__name__,
                message="Не удалось прочитать таблицы приложения. Подробности записаны в журнал.",
            )

    def get_appendix_tables(appendix_number: str) -> str:
        """Получить список сохранённых таблиц приложения НК.

        Передавай номер приложения точно так, как он указан в НК:
        например '1', '15/1', '32/2'. Возвращает ID таблиц, названия,
        количество строк и контрольную сумму актуальной версии. Используй
        полученный table_id для search_appendix_rows или get_appendix_table.
        """
        def action() -> str:
            number = str(appendix_number).strip()
            if not number:
                raise ValueError("appendix_number не должен быть пустым")

            sql = text("""
                SELECT
                    t.id AS table_id,
                    t.appendix_number,
                    t.table_number,
                    t.title,
                    t.source_url,
                    v.row_count,
                    v.version_no,
                    v.content_hash,
                    v.imported_at
                FROM nk_appendix_tables AS t
                JOIN nk_appendix_table_versions AS v
                  ON v.table_id = t.id
                 AND v.is_current IS TRUE
                WHERE t.appendix_number = :appendix_number
                ORDER BY t.table_number, t.id
            """)

            with Session(engine) as session:
                records = session.execute(
                    sql, {"appendix_number": number}
                ).mappings().all()

            if not records:
                return _json_result(
                    status="NOT_FOUND",
                    appendix_number=number,
                    message="В базе нет сохранённых таблиц этого приложения.",
                )

            tables = [
                {
                    "table_id": int(row["table_id"]),
                    "appendix_number": row["appendix_number"],
                    "table_number": row["table_number"],
                    "title": row["title"],
                    "row_count": row["row_count"],
                    "version_no": row["version_no"],
                    "content_hash": row["content_hash"],
                    "imported_at": row["imported_at"],
                }
                for row in records
            ]

            return _json_result(
                status="ok",
                appendix_number=number,
                table_count=len(tables),
                tables=tables,
            )

        return _run("get_appendix_tables", action)

    def get_appendix_table(
        table_id: int,
        start_row: int = 0,
        limit: int = 40,
    ) -> str:
        """Прочитать часть таблицы приложения НК.

        table_id бери из get_appendix_tables. start_row — индекс первой строки
        с нуля; limit — число возвращаемых строк (максимум 100). Ответ содержит
        номера строк с единицы, ячейки каждой строки и индекс следующей порции.
        Используй для чтения заголовков, примечаний и соседних строк.
        """
        def action() -> str:
            tid = _bounded_int(table_id, "table_id", 1, 2**63 - 1)
            offset = _bounded_int(start_row, "start_row", 0, 10**9)
            page_size = _bounded_int(limit, "limit", 1, 100)

            metadata_sql = text("""
                SELECT t.id AS table_id, t.appendix_number, t.table_number,
                       t.title, v.row_count, v.version_no
                FROM nk_appendix_tables AS t
                JOIN nk_appendix_table_versions AS v
                  ON v.table_id = t.id AND v.is_current IS TRUE
                WHERE t.id = :table_id
            """)
            rows_sql = text("""
                SELECT e.ordinality AS row_number, e.row_data
                FROM nk_appendix_table_versions AS v
                CROSS JOIN LATERAL jsonb_array_elements(v.rows)
                    WITH ORDINALITY AS e(row_data, ordinality)
                WHERE v.table_id = :table_id
                  AND v.is_current IS TRUE
                  AND e.ordinality > :start_row
                  AND e.ordinality <= :end_exclusive
                ORDER BY e.ordinality
            """)

            with Session(engine) as session:
                metadata = session.execute(
                    metadata_sql, {"table_id": tid}
                ).mappings().first()
                if metadata is None:
                    return _json_result(status="NOT_FOUND", table_id=tid)

                records = session.execute(
                    rows_sql,
                    {
                        "table_id": tid,
                        "start_row": offset,
                        "end_exclusive": offset + page_size,
                    },
                ).mappings().all()

            rows = [
                {
                    "row_number": int(record["row_number"]),
                    "cells": _row_cells(record["row_data"]),
                }
                for record in records
            ]
            next_start = offset + len(rows)
            total_rows = int(metadata["row_count"] or 0)

            return _json_result(
                status="ok",
                table_id=tid,
                appendix_number=metadata["appendix_number"],
                table_number=metadata["table_number"],
                title=metadata["title"],
                version_no=metadata["version_no"],
                total_rows=total_rows,
                start_row=offset,
                rows=rows,
                has_more=next_start < total_rows,
                next_start_row=next_start if next_start < total_rows else None,
            )

        return _run("get_appendix_table", action)

    def search_appendix_rows(
        appendix_number: str,
        query: str,
        table_id: int | None = None,
        context_rows: int = 1,
        limit: int = 20,
    ) -> str:
        """Найти строки по тексту в одной или всех таблицах приложения НК.

        appendix_number — номер приложения (например '1' или '15/1').
        query — текст для поиска в ячейках; поиск без учёта регистра и как
        буквальное подстрочное совпадение. table_id необязателен: если указан,
        поиск ограничивается одной таблицей из get_appendix_tables.
        context_rows — число соседних строк до и после совпадения (0–5).
        limit — максимум совпавших строк (1–50). Результат содержит полную
        строку, номера совпавших ячеек и соседние строки для контекста.
        """
        def action() -> str:
            number = str(appendix_number).strip()
            needle = str(query).strip()
            if not number:
                raise ValueError("appendix_number не должен быть пустым")
            if not needle:
                raise ValueError("query не должен быть пустым")

            context = _bounded_int(context_rows, "context_rows", 0, 5)
            result_limit = _bounded_int(limit, "limit", 1, 50)
            tid = None
            if table_id is not None:
                tid = _bounded_int(table_id, "table_id", 1, 2**63 - 1)

            # Ищем буквальную подстроку в тексте ячеек JSONB.
            # position() используется вместо LIKE, чтобы символы % и _
            # в запросе не трактовались как шаблонные символы.
            search_sql = text("""
                WITH expanded AS (
                    SELECT
                        t.id AS table_id,
                        t.appendix_number,
                        t.table_number,
                        t.title,
                        e.ordinality AS row_number,
                        e.row_data
                    FROM nk_appendix_tables AS t
                    JOIN nk_appendix_table_versions AS v
                      ON v.table_id = t.id AND v.is_current IS TRUE
                    CROSS JOIN LATERAL jsonb_array_elements(v.rows)
                      WITH ORDINALITY AS e(row_data, ordinality)
                    WHERE t.appendix_number = :appendix_number
                      AND (:table_id IS NULL OR t.id = :table_id)
                ), matches AS (
                    SELECT *
                    FROM expanded AS x
                    WHERE EXISTS (
                        SELECT 1
                        FROM jsonb_array_elements(
                            CASE
                              WHEN jsonb_typeof(x.row_data) = 'array'
                              THEN x.row_data
                              ELSE '[]'::jsonb
                            END
                        ) AS c(value)
                        WHERE position(
                            lower(:query) IN lower(
                                coalesce(c.value ->> 'text', c.value #>> '{}', '')
                            )
                        ) > 0
                    )
                )
                SELECT
                    m.table_id, m.appendix_number, m.table_number,
                    m.title, m.row_number, m.row_data,
                    (SELECT count(*) FROM matches) AS total_matches
                FROM matches AS m
                ORDER BY m.table_number, m.row_number
                LIMIT :limit
            """)

            context_sql = text("""
                SELECT e.ordinality AS row_number, e.row_data
                FROM nk_appendix_table_versions AS v
                CROSS JOIN LATERAL jsonb_array_elements(v.rows)
                  WITH ORDINALITY AS e(row_data, ordinality)
                WHERE v.table_id = :table_id
                  AND v.is_current IS TRUE
                  AND e.ordinality BETWEEN :from_row AND :to_row
                ORDER BY e.ordinality
            """)

            with Session(engine) as session:
                hits = session.execute(
                    search_sql,
                    {
                        "appendix_number": number,
                        "table_id": tid,
                        "query": needle.casefold(),
                        "limit": result_limit,
                    },
                ).mappings().all()

                if not hits:
                    # Distinguish an absent appendix from a valid search with no match.
                    exists = session.execute(
                        text("""
                            SELECT EXISTS (
                                SELECT 1 FROM nk_appendix_tables
                                WHERE appendix_number = :appendix_number
                                  AND (:table_id IS NULL OR id = :table_id)
                            )
                        """),
                        {"appendix_number": number, "table_id": tid},
                    ).scalar_one()
                    if not exists:
                        return _json_result(
                            status="NOT_FOUND",
                            appendix_number=number,
                            table_id=tid,
                            message="Приложение или таблица не найдены в реестре.",
                        )
                    return _json_result(
                        status="NO_MATCH",
                        appendix_number=number,
                        table_id=tid,
                        query=needle,
                        total_matches=0,
                        matches=[],
                    )

                matches_out = []
                total_matches = int(hits[0]["total_matches"])

                for hit in hits:
                    row_number = int(hit["row_number"])
                    raw_row = hit["row_data"]
                    cells = _row_cells(raw_row)
                    matched_cells = [
                        index for index, value in enumerate(cells)
                        if needle.casefold() in value.casefold()
                    ]

                    context_records = session.execute(
                        context_sql,
                        {
                            "table_id": int(hit["table_id"]),
                            "from_row": max(1, row_number - context),
                            "to_row": row_number + context,
                        },
                    ).mappings().all()

                    context_out = [
                        {
                            "row_number": int(record["row_number"]),
                            "cells": _row_cells(record["row_data"]),
                        }
                        for record in context_records
                    ]

                    matches_out.append({
                        "table_id": int(hit["table_id"]),
                        "table_number": hit["table_number"],
                        "title": hit["title"],
                        "row_number": row_number,
                        "matched_cells": matched_cells,
                        "row": cells,
                        "context_rows": context_out,
                    })

            return _json_result(
                status="ok",
                appendix_number=number,
                query=needle,
                total_matches=total_matches,
                returned_matches=len(matches_out),
                truncated=total_matches > len(matches_out),
                matches=matches_out,
            )

        return _run("search_appendix_rows", action)

    # Return search first in the list, but the model chooses based on tool descriptions.
    return [get_appendix_tables, search_appendix_rows, get_appendix_table]
