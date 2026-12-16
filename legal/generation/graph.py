"""Один снимок выбранного кодекса. Связи CONTAINS задают порядок чтения."""

import re

from ..sources import SOURCES
from ..values import digest

QUERY = """MATCH (n:Node) WHERE n.id STARTS WITH $prefix
OPTIONAL MATCH (n)-[r:CONTAINS]->(c:Node)
WHERE c.id STARTS WITH $prefix
WITH n,c,r ORDER BY coalesce(r.order,c.order,0), c.id
RETURN n.id AS id,n.level AS level,coalesce(n.name,n.title,n.id) AS name,
coalesce(n.content,'') AS text,collect(c.id) AS children"""


def number(value):
    if not re.fullmatch(r"\d+(?:[.^]\d+)*", value):
        raise ValueError("Проверьте номер статьи")
    return tuple(map(int, re.split(r"[.^]", value)))


class GraphSnapshot:
    def __init__(self, corpus, code):
        rows = corpus.nav.graph.execute_query(QUERY, {"prefix": code + ":"})
        self.nodes = {r["id"]: r for r in rows}
        self.parent = {}
        for row in rows:
            for child in row["children"]:
                self.parent.setdefault(child, row["id"])
        if not self.nodes:
            raise ValueError("Кодекс не найден в графе")

    def walk(self, key, depth=-1):
        visited = set()
        stack = [(key, 0)]
        while stack:
            node, d = stack.pop()
            if node in visited:
                continue
            visited.add(node)
            yield self.nodes[node]
            if d != depth:
                stack.extend((child, d + 1) for child in reversed(self.nodes[node]["children"]))

    def ancestors(self, key):
        seen = {key}
        parents = []
        while key in self.parent and self.parent[key] not in seen:
            key = self.parent[key]
            seen.add(key)
            parents.append(self.nodes[key])
        return parents[::-1]

    def roots(self, opt):
        if opt.root and opt.root not in self.nodes:
            raise ValueError("Узел не найден")
        start = number(opt.first) if opt.first else ()
        end = number(opt.last) if opt.last else None
        if end and end < start:
            raise ValueError("Диапазон статей задан в обратном порядке")
        rows = (
            self.walk(opt.root)
            if opt.root
            else sorted(
                self.nodes.values(),
                key=lambda r: [
                    (0, int(x)) if x.isdigit() else (1, x) for x in re.split(r"(\d+)", r["id"])
                ],
            )
        )
        for r in rows:
            if opt.level == "self":
                if r["id"] != opt.root:
                    break
            elif {"abz": "a", "subp": "sp"}.get(r["level"], r["level"]) != opt.level:
                continue
            if start or end:
                match = re.match(r"^[a-z]+:art-([0-9.^]+)(?::|$)", r["id"])
                if not match:
                    continue
                n = number(match[1])
                if n < start or (end and n > end):
                    continue
            yield r

    def unit(self, r, kind, opt):
        node = r["id"]
        article = ":".join(node.split(":")[:2])
        if ":art-" not in article:
            if kind == "concepts" or r["level"] not in ("sec", "subsec", "ch"):
                return None
            article = node
        parents = self.ancestors(node) if opt.parents else []
        depth = opt.depth
        if kind == "concepts" and not opt.children:
            depth = 0
        parts = [p for p in self.walk(node, depth) if p["text"].strip()]
        if not parts:
            return None

        def render(rows):
            return "\n\n".join(f"[{x['id']}] {x['text']}" for x in rows)

        context = " / ".join(x["name"] for x in parents)
        title = self.nodes.get(article, r)["name"]
        text = render(parts)
        return dict(
            code=opt.code,
            code_name=SOURCES[opt.code].name,
            kind=kind,
            node=node,
            article=article,
            title=title,
            name=r["name"],
            ids=[p["id"] for p in parts],
            parents=[p["id"] for p in parents],
            context=context,
            own=r["text"],
            chapter=next((p["name"] for p in reversed(parents) if p["level"] == "ch"), ""),
            children=render([p for p in parts if p["id"] != node]),
            text=text,
            hash=digest([node, r["name"], title, context, text]),
        )
