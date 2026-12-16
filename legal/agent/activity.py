"""Сжатое представление протокола для интерфейса. Полные события остаются в SQLite."""

import json

NAMES = {
    "special":"Узкая задача",
    "blank": "Создание пустого файла",
    "prepare": "Разбор вопроса",
    "retrieve": "Поиск кандидатов",
    "overview": "Обзор резюме",
    "read": "Первичное чтение",
    "assistant": "Выбор действия моделью",
    "tools": "Вызовы модели",
    "conclusion": "Проверка ссылок и ответ",
}
LABELS = {
    "search_practice": "Поиск судебной практики",
    "practice_by_node": "Практика по норме",
    "read_practice": "Чтение позиции и выдержек",
    "quote_article":"Цитирование нормы",
    "quote_document":"Цитирование документа",
    "trace_articles":"Поиск цепочки отсылок",
    "clarify":"Уточнение кодекса",
    "create_blank_draft": "Пустой файл",
    "create_txt_draft": "Черновик TXT",
    "create_word_draft": "Черновик Word",
    "create_excel_draft": "Расчёт Excel",
    "create_pdf_draft": "Черновик PDF",
    "list_documents": "Оглавление дела",
    "get_document_summary": "Резюме документа",
    "search_in_document": "Поиск в деле",
    "read_document": "Чтение документа",
    "get_text": "Чтение текста",
    "search_archive": "Поиск в архиве",
    "get_toc": "Оглавление",
    "list_children": "Структура",
    "get_node": "Карточка",
    "get_references": "Ссылки",
    "find_articles": "Поиск статей",
    "search_similar_concepts": "Поиск понятий",
    "get_concept_articles": "Статьи по понятию",
    "search_summaries": "Поиск резюме",
    "get_appendix_tables": "Таблицы приложения",
    "get_appendix_table": "Чтение таблицы",
    "search_appendix_rows": "Поиск в приложении",
}
STATUS = {
    "repeated": "повтор пропущен",
    "unknown_tool": "нет такого инструмента",
    "invalid_arguments": "ошибка аргументов",
    "invalid_scope_or_value": "проверьте область поиска",
    "batch_limit": "превышен лимит пакета",
    "NOT_FOUND": "не найдено",
    "NO_MATCH": "нет совпадений",
    "error": "ошибка вызова",
    "ERROR": "ошибка вызова",
}


def describe(event):
    if "query" in event:
        terms = {"summary": "резюме", "concept": "понятия", "title": "заголовки"}
        counts = ", ".join(f"{terms[k]} {v}" for k, v in event["counts"].items())
        return f"«{event['query']}» · {counts}"
    if "tool" not in event:
        return ""
    try:
        args = event.get("args") or json.loads(event.get("arguments", "{}"))
    except (ValueError, TypeError):
        args = {}
    target = ""
    if isinstance(args, dict):
        target = next(
            (
                str(args[k])[:160]
                for k in (
                    "position_id",
                    "filename",
                    "title",
                    "query",
                    "document_id",
                    "node_id",
                    "table_id",
                    "appendix_number",
                    "source_id",
                )
                if args.get(k)
            ),
            "",
        )
    name = LABELS.get(event["tool"], "Инструмент")
    if event["status"] == "invalid_arguments" and isinstance(event.get("output"), dict):
        errors = event["output"].get("errors", [])
        fields = [str(e["field"][0]) for e in errors if e.get("field")]
        if fields:
            target += " · поля " + ", ".join(fields)
    status = STATUS.get(event["status"], "выполнено" if event["status"] == "ok" else "ошибка")
    return " · ".join(x for x in (name, target, status) if x)


def for_browser(report):
    result = report.copy()
    trace = result.pop("trace", [])
    if trace:
        result["activity"] = [
            dict(
                label=NAMES[step["stage"]],
                ms=step["ms"],
                requested=step["stage"] == "tools",
                lines=list(filter(None, map(describe, step["events"]))),
            )
            for step in trace
        ]
    return result
