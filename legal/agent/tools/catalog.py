from dataclasses import dataclass

from . import inputs as fields


@dataclass(frozen=True)
class Tool:
    title: str
    args: type[fields.Input]

    def describe(self, name):
        schema = self.args.model_json_schema()
        schema.pop("title", None)
        return dict(
            type="function", function=dict(name=name, description=self.title, parameters=schema)
        )


LOCAL = {
    "get_text": Tool("Прочитать статью или пункт по node_id", fields.Node),
    "search_archive": Tool("Смысловой поиск в локальном архиве", fields.Query),
}
CORPUS = {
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
    tools = dict(LOCAL)
    if materials:
        tools.update(DOCUMENTS)
    if external is not None:
        tools.update(CORPUS)
        if "nk" in scope:
            tools.update(TAX)
    return tools
