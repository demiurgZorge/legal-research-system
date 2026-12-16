from time import perf_counter

from ..agent.prompts import selection_prompt
from ..context.manager import ContextManager
from ..corpus import scope
from ..jobs.context import Cancelled, checkpoint
from ..values import numbers
from .catalog import Catalog
from .ranking import combine, evaluate, expand


class Comparison:
    def __init__(self, corpus, ai, settings):
        self.corpus = corpus
        self.ai = ai
        self.cfg = settings
        self.catalog = Catalog(corpus)

    def mark(self, label):
        end = perf_counter()
        self.timing[label] = round((end - self.last) * 1000, 1)
        self.last = end

    def retrieve(self, query, codes, vector):
        cfg = self.cfg
        response = self.corpus.call(
            "find_articles", dict(query=query, sources=codes, titles_only=True, limit=cfg["titles"])
        )
        if response["status"] not in ("ok", "NOT_FOUND", "NO_MATCH"):
            raise ValueError(response.get("error_type", "Ошибка поиска заголовков"))
        titles = {r["id"]: r["title"] for r in response.get("articles", [])[: cfg["titles"]]}
        checkpoint()
        self.mark("Заголовки")
        concepts = {}
        used = set()
        for r in self.corpus.index.concepts(vector, codes, cfg["concepts"]):
            if r["distance"] > cfg["concept_distance"]:
                continue
            used.add(str(r["concept_id"]))
            for key in r["article_ids"]:
                if key.partition(":")[0] in codes:
                    concepts.setdefault(key, dict(text=r["concept"], distance=r["distance"]))
        self.mark("Понятия")
        checkpoint()
        summaries = {
            r["article_id"]: dict(text=r["summary"], distance=r["distance"], point=r["point_id"])
            for r in self.corpus.index.summaries(vector, codes, cfg["summaries"])
            if r["distance"] <= cfg["summary_distance"]
        }
        self.mark("Резюме")
        related = expand(self.catalog, concepts, used, codes, self.ai.space, cfg)
        self.mark("Переходы через понятия")
        return dict(title=titles, concept=concepts, summary=summaries, related=related)

    def review(self, query, ids, titles, vector, info):
        rows = self.catalog.menu(ids, self.ai.space, vector)
        selected = [i for i in ids if i in rows][: self.cfg["review"]]
        if not selected:
            info["warning"] = "Нет резюме для обзора"
            return []
        menu = [[n, i, titles.get(i, i), rows[i]["summary"]] for n, i in enumerate(selected, 1)]
        prompt = selection_prompt(self.cfg["k"])
        request = ContextManager(self.ai).pack(
            "Обзор в лаборатории", prompt, dict(question=query, menu=menu)
        )
        info.update(
            estimate=request.estimate, reviewed=len(request.data["menu"]), cuts=request.cuts
        )
        with request.watch() as usage:
            answer = self.ai.json(prompt, request.data)
        info.update(usage or {})
        return [
            selected[n - 1]
            for n in numbers(answer.get("numbers"), info["reviewed"])[: self.cfg["k"]]
        ]

    def run(self, question):
        self.timing = {}
        start = self.last = perf_counter()
        query = question["query"]
        vector = self.ai.vector(query)
        self.mark("Общий эмбеддинг запроса")
        groups = self.retrieve(query, scope(question["code"]), vector)
        ranks = {key: list(rows) for key, rows in groups.items()}
        ranks["combined"] = combine(groups, self.cfg)
        ids = set().union(*ranks.values())
        titles = self.corpus.nav.titles(ids)
        self.mark("Объединение и названия")
        info = {}
        if self.cfg["review"]:
            checkpoint()
            try:
                reviewed = self.review(query, ranks["combined"], titles, vector, info)
                if info.get("reviewed"):
                    ranks["review"] = reviewed
            except Cancelled:
                raise
            except Exception as exc:
                info["warning"] = (
                    "Обзор не выполнен · " + str(exc)[:200]
                    if isinstance(exc, ValueError)
                    else "Ошибка обзора · " + type(exc).__name__
                )
            self.mark("Обзор LLM с подготовкой")
        scores = {key: evaluate(items, question, self.cfg["k"]) for key, items in ranks.items()}
        return dict(
            question=question,
            ranks=ranks,
            details=groups,
            titles=titles,
            metrics=scores,
            usage=info,
            timing=self.timing,
            ms=round((perf_counter() - start) * 1000),
        )
