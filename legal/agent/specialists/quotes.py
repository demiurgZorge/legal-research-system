"""Исполнители имеют доступ только к заданному источнику и разрешённой области."""

import re

from ..tools.evidence import read_source

ARTICLE = re.compile(r"[a-z]+:art-\d+(?:[.^]\d+)?")
NODE = re.compile(ARTICLE.pattern + r"(?::[a-z]+-\d+(?:[.^]\d+)?)*")


def validate(node, scope, pattern=NODE):
    if not pattern.fullmatch(node) or node.split(":")[0] not in scope:
        raise ValueError("Проверьте адрес и выбранный кодекс")


class ArticleAgent:
    def __init__(self, store, corpus):
        self.store, self.corpus = store, corpus

    def run(self, scope, node_id):
        validate(node_id, scope)
        rows = read_source(self.store, self.corpus, node_id, self.corpus is not None)
        return rows


class DocumentAgent:
    def __init__(self, repo):
        self.repo = repo

    def run(self, case, document_id, start, count=1, filename=None):
        if filename:
            matches = [
                f for f in self.repo.files(case) if f["name"].casefold() == filename.casefold()
            ]
            if len(matches) != 1:
                return []
            document_id = matches[0]["id"]
        if not document_id or not 1 <= start <= 50000:
            return []
        parts = self.repo.parts(case, document_id, start=start, limit=count)
        if len(parts) != count or parts[-1]["num"] != start + count - 1:
            return []
        return [
            dict(
                article=f"case:{document_id}",
                point=f"case:{document_id}:{p['num']}",
                title=f"{p['name']} · {p['label']}",
                original=p["body"],
            )
            for p in parts
        ]
