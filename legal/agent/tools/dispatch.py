"""Разрешённые операции чтения. Ограничения области проверяются до обращения к БД."""

from ...documents.navigation import Navigation
from ...retrieval.ranking import rank
from ..specialists.service import Specialists
from .catalog import DOCUMENTS, PRACTICE
from .evidence import read_source, table_sources


class Dispatcher:
    def __init__(self, store, ai, corpus):
        self.store, self.ai, self.corpus = store, ai, corpus

    def execute(self, name, args, state):
        if name in ("trace_articles", "quote_article", "quote_document"):
            return Specialists(self.store, self.corpus).execute(
                name, args, state["scope"], state["dialog"]
            )
        if name in DOCUMENTS:
            return Navigation(self.store.documents).execute(name, args, state["dialog"])
        codes = state["scope"]
        source = args.get("source_id") or state["code"]
        if source and source not in codes:
            raise ValueError("Кодекс за пределами выбранной области")
        node = args.get("node_id")
        if node and state["code"] and not node.startswith(state["code"] + ":"):
            raise ValueError("Узел вне выбранного кодекса")
        if name in PRACTICE:
            from ...practice.agent import execute

            return execute(self.corpus.index, name, args, source)
        if name == "search_archive":
            hits = self.store.retrieve(self.ai.vector(args["query"]), self.ai.space)
            return rank(
                [
                    [
                        h
                        for h in hits
                        if not state["code"] or h["article"].startswith(state["code"] + ":")
                    ]
                ]
            )[:12], []
        if name == "get_text":
            return self.read(node, state)
        if name == "find_articles":
            args = dict(query=args["query"], sources=[source] if source else codes, limit=20)
        if name in ("search_similar_concepts", "search_summaries"):
            route = "concepts" if name == "search_similar_concepts" else "summaries"
            return self.corpus.call(route, dict(query=args["query"], source_id=source))[:15], []
        if name == "list_children":
            args = dict(args, limit=100)
        if name == "get_appendix_table":
            args = dict(args, limit=10)
        if name == "search_appendix_rows":
            args = dict(args, limit=8, context_rows=0)
        result = self.corpus.call(name, args)
        if name in ("get_appendix_table", "search_appendix_rows"):
            return result, table_sources(result)
        return result, []

    def read(self, node, state):
        if self.corpus is not None and node.partition(":")[0] in state["scope"]:
            rows = read_source(self.store, self.corpus, node, True)
        else:
            rows = read_source(self.store, self.corpus, node, False)
        return dict(status="ok" if rows else "NOT_FOUND", fragments=rows), rows
