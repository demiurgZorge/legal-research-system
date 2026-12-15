from ...context.monitor import local_step
from ..activity import LABELS
from .path import PathAgent
from .quotes import ArticleAgent, DocumentAgent


class Specialists:
    def __init__(self, store, corpus):
        self.article = ArticleAgent(store, corpus)
        self.document = DocumentAgent(store.documents)
        self.path = PathAgent(corpus)

    def execute(self, tool, args, scope, case):
        rows = []
        if tool == "trace_articles":
            result = self.path.run(scope, **args)
        else:
            if tool == "quote_article":
                rows = self.article.run(scope, **args)
            elif tool == "quote_document":
                rows = self.document.run(case, **args)
            result = (
                dict(status="ok", quotes=rows)
                if rows
                else dict(
                    status="NOT_FOUND",
                    message="Указанный текст не найден. Проверьте адрес источника.",
                )
            )
        local_step(LABELS[tool], args, result)
        return result, rows

    def __call__(self, state):
        task = state["special"]
        tool, args = task["tool"], task["args"]
        if tool == "clarify":
            result, rows = dict(status="clarify", message=task["message"]), []
            local_step("Уточнение кодекса", {}, result)
        else:
            result, rows = self.execute(tool, args, state["scope"], state["dialog"])
        event = dict(tool=tool, args=args, status=result["status"], output=result)
        return dict(
            queries=[],
            candidates=[],
            selected=[],
            evidence=rows,
            claims=[],
            unknowns=[],
            facts={},
            status="specialist",
            stop="completed",
            special_result={k: v for k, v in result.items() if k != "quotes"},
            _events=[event],
        )
