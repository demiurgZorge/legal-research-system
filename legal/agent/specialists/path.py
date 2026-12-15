"""Поиск кратчайшей цепочки по исходящим ссылкам, с защитой от циклов."""

from collections import deque

from ...jobs.context import checkpoint, limit
from .quotes import ARTICLE, validate


class PathAgent:
    def __init__(self, corpus):
        self.corpus = corpus

    def run(self, scope, start_id, end_id):
        validate(start_id, scope, ARTICLE)
        validate(end_id, scope, ARTICLE)
        if start_id == end_id:
            raise ValueError("Укажите две разные статьи")
        if self.corpus is None:
            return dict(status="NOT_FOUND", message="Для проверки ссылок подключите граф кодексов.")
        queue = deque([([start_id], [])])
        seen = {start_id}
        visited = 0
        clipped = False
        while queue and visited < limit("visits"):
            path, edges = queue.popleft()
            if len(edges) >= limit("depth"):
                clipped = True
                continue
            checkpoint()
            visited += 1
            node = path[-1]
            # Для реального графа учитываем и ссылки, записанные на дочерних пунктах.
            query = getattr(type(self.corpus), "article_links", None)
            if query:
                refs = self.corpus.article_links(node)
            else:
                result = self.corpus.call(
                    "get_references", dict(node_id=node, direction="out", limit=200)
                )
                if result.get("status") == "ERROR":
                    raise RuntimeError("Ошибка чтения ссылок")
                refs = result.get("references", [])
            clipped |= len(refs) >= 200
            for ref in refs:
                target = ":".join(ref["target_id"].split(":")[:2])
                if (
                    target in seen
                    or not ARTICLE.fullmatch(target)
                    or target.partition(":")[0] not in scope
                ):
                    continue
                if ref["source_id"].split(":")[:2] != node.split(":"):
                    continue
                route = path + [target]
                links = edges + [ref]
                if target == end_id:
                    return dict(status="ok", path=route, edges=links, visited=visited)
                seen.add(target)
                queue.append((route, links))
        message = (
            "Путь не найден в пределах лимитов."
            if clipped or queue
            else "В графе нет пути по исходящим ссылкам в выбранной области."
        )
        return dict(status="NOT_FOUND", message=message, visited=visited)
