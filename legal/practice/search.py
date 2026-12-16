from ..values import encode
from .repository import installed

# Фильтр по статье включает её пункты. При поиске по конкретному узлу
# отбираем его самого и вложенные узлы, исключая совпадения вроде 36 и 366.
SCOPE = """(%s::text='' OR EXISTS (
    SELECT 1 FROM unnest(p.nodes) n WHERE split_part(n,':',1)=%s))"""
FIELDS = """p.id AS position_id,p.nodes,d.body->>'source' AS source,d.body->>'year' AS year,
    d.body->>'kind' AS kind,p.body->>'question' AS question"""


def search(index, code="", vector=None, node="", limit=6):
    code = code or ""
    with index.connect() as db:
        if not installed(db):
            return []
        if node:
            return db.execute(
                f"""SELECT {FIELDS} FROM practice_positions p
                JOIN practice_documents d ON d.id=p.document WHERE {SCOPE}
                AND EXISTS(SELECT 1 FROM unnest(p.nodes) n WHERE n=%s OR starts_with(n,%s))
                ORDER BY year DESC,p.id LIMIT %s""",
                (code, code, node, node + ":", limit),
            ).fetchall()
        if vector is None:
            return []
        return db.execute(
            f"""SELECT {FIELDS},min(v.embedding <=> %s::vector) AS distance
            FROM practice_positions p JOIN practice_documents d ON p.document=d.id
            JOIN practice_vectors v ON v.position_id=p.id
            WHERE d.model=%s AND vector_dims(v.embedding)=%s AND {SCOPE}
            GROUP BY p.id,d.id ORDER BY distance,p.id LIMIT %s""",
            (encode(vector), index.ai.space, len(vector), code, code, limit),
        ).fetchall()


def read(index, key, code=""):
    rows = index.rows(
        f"""SELECT d.body AS document,p.body AS position,d.revision
        FROM practice_positions p JOIN practice_documents d ON d.id=p.document
        WHERE p.id=%s AND {SCOPE}""",
        key,
        code or "",
        code or "",
    )
    if not rows:
        raise ValueError("Позиция вне области поиска или удалена")
    return rows[0]


KINDS = {
    "review": "Обзор",
    "plenum": "Постановление Пленума",
    "presidium": "Постановление Президиума",
    "decision": "Судебное решение",
}


def evidence(key, card):
    doc = card["document"]
    heading = f"{KINDS[doc['kind']]} · {doc['year']} · {doc['title']}"
    if doc["coverage"] == "partial":
        heading += " (частичный разбор)"
    for i, part in enumerate(card["position"]["excerpts"], 1):
        yield dict(
            article="practice:" + key,
            point=f"practice:{key}:{card['revision'][:12]}:{i}",
            title=f"{heading} · {doc['source']} · {part['locator']}",
            original=part["quote"],
            practice=True,
            kind=doc["kind"],
            year=doc["year"],
        )
