from dataclasses import dataclass

from pydantic import BaseModel

from ...drafts.blank import BlankDraft
from ...drafts.inputs import Calculation, PdfDraft, PlainTextDraft, TextDraft
from . import inputs as fields


@dataclass(frozen=True)
class Tool:
    title: str
    args: type[BaseModel]

    def describe(self, name):
        schema = self.args.model_json_schema()
        schema.pop("title", None)
        if self.args is Calculation:
            schema["properties"]["rows"]["items"] = schema.pop("$defs")["Charge"]
        return dict(
            type="function", function=dict(name=name, description=self.title, parameters=schema)
        )


DRAFTS = {
    "create_blank_draft": Tool(
        "Создать пустой файл без заголовков и текста с точным именем.", BlankDraft
    ),
    "create_txt_draft": Tool("Создать простой текстовый файл TXT в UTF-8.", PlainTextDraft),
    "create_word_draft": Tool(
        "Создать редактируемый черновик Word DOCX по просьбе пользователя.", TextDraft
    ),
    "create_pdf_draft": Tool(
        "Создать черновик PDF. Для копии Word в этом ответе передай тот же title без body.",
        PdfDraft,
    ),
    "create_excel_draft": Tool(
        "Создать Excel XLSX с формулами штрафов и пеней по известным данным. Отдельная строка на каждый период.",
        Calculation,
    ),
}

LOCAL = {
    "quote_article": Tool(
        "Получить дословный текст статьи или пункта по точному node_id", fields.Node
    ),
    "get_text": Tool("Прочитать статью или пункт по node_id", fields.Node),
    "search_archive": Tool("Смысловой поиск в локальном архиве", fields.Query),
}
PRACTICE = {
    "search_practice": Tool("Найти позиции судебной практики по вопросу или обстоятельствам", fields.Query),
    "practice_by_node": Tool("Практика по ID статьи или пункта с вложенными узлами", fields.Node),
    "read_practice": Tool("Открыть позицию по position_id и прочитать выдержки для цитирования", fields.Position),
}
CORPUS = {
    "trace_articles": Tool(
        "Найти цепочку исходящих отсылок от start_id до end_id, например gk:art-43", fields.Trace
    ),
    "get_toc": Tool("Прочитать оглавление кодекса", fields.Outline),
    "list_children": Tool("Раскрыть раздел, главу или статью", fields.Node),
    "get_node": Tool("Узнать название и положение узла в кодексе", fields.Node),
    "get_references": Tool("Проверить отсылки между нормами", fields.Links),
    "find_articles": Tool("Найти статьи по номеру или словам", fields.Search),
    "search_similar_concepts": Tool("Найти понятия и связанные статьи", fields.Search),
    "get_concept_articles": Tool("Получить статьи по идентификатору понятия", fields.Concept),
    "search_summaries": Tool("Найти резюме пунктов по смыслу", fields.Search),
}
TAX = {
    "get_appendix_tables": Tool("Список таблиц приложения НК", fields.Appendix),
    "get_appendix_table": Tool("Строки таблицы приложения НК", fields.Table),
    "search_appendix_rows": Tool("Поиск строк по тексту в приложении НК", fields.Rows),
}


DOCUMENTS = {
    "quote_document": Tool(
        "Дословно процитировать фрагменты документа по номеру", fields.QuoteDocument
    ),
    "list_documents": Tool(
        "Оглавление дела и обзор. По 6 документов начиная с offset", fields.FileList
    ),
    "get_document_summary": Tool("Сохранённое резюме документа", fields.Document),
    "search_in_document": Tool(
        "Поиск подстроки в деле или файле, по 3 результата с offset. num — номер фрагмента",
        fields.FileSearch,
    ),
    "read_document": Tool(
        "Чтение 3 фрагментов от start (номер num, начиная с 1) для цитирования", fields.ReadDocument
    ),
}


def catalog(external, scope, materials=False):
    tools = {**LOCAL, **DRAFTS}
    if materials:
        tools.update(DOCUMENTS)
    if external is not None:
        tools.update(CORPUS)
        if getattr(external, "supports_practice", False) is True:
            tools.update(PRACTICE)
        if "nk" in scope:
            tools.update(TAX)
    return tools
