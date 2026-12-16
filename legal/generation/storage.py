"""Точные связи и происхождение. article_ids остаётся проекцией для старого поиска."""

from ..pipeline import IndexWriter, key
from ..values import encode, now
from .normalize import normalize

DDL = [
    """CREATE TABLE IF NOT EXISTS legal_generation_links(
 code text NOT NULL,concept_id text NOT NULL,node text NOT NULL,article text NOT NULL,
 PRIMARY KEY(code,concept_id,node))""",
    """CREATE INDEX IF NOT EXISTS generation_by_node ON legal_generation_links(code,node)""",
    """CREATE TABLE IF NOT EXISTS legal_generation_state(
 code text NOT NULL,kind text NOT NULL,node text NOT NULL,meta jsonb NOT NULL,
 PRIMARY KEY(code,kind,node))""",
    """CREATE TABLE IF NOT EXISTS legal_generation_codes(code text PRIMARY KEY)""",
]


def lock(db):
    db.execute("SELECT pg_advisory_xact_lock(617309142)")


def initialize(db, code):
    lock(db)
    if ready(db, code):
        return
    for sql in DDL:
        db.execute(sql)
    if db.execute(
        "INSERT INTO legal_generation_codes VALUES(%s) ON CONFLICT DO NOTHING RETURNING code",
        (code,),
    ).fetchone():
        db.execute(
            """INSERT INTO legal_generation_links(code,concept_id,node,article)
            SELECT code_id,id,x.node,split_part(x.node,':',1)||':'||split_part(x.node,':',2)
            FROM legal_concept_embeddings CROSS JOIN LATERAL jsonb_array_elements_text(article_ids) AS x(node)
            WHERE code_id=%s ON CONFLICT DO NOTHING""",
            (code,),
        )


def ready(db, code):
    if not db.execute("SELECT to_regclass('legal_generation_codes') AS t").fetchone()["t"]:
        return False
    return bool(
        db.execute("SELECT code FROM legal_generation_codes WHERE code=%s", (code,)).fetchone()
    )


def project(db, code, ids):
    if not ids:
        return
    db.execute(
        """UPDATE legal_concept_embeddings c SET article_ids=(
        SELECT jsonb_agg(DISTINCT article ORDER BY article) FROM legal_generation_links l
        WHERE l.code=c.code_id AND l.concept_id=c.id),updated_at=now()
        WHERE c.code_id=%s AND c.id=ANY(%s) AND EXISTS(
        SELECT 1 FROM legal_generation_links l WHERE l.code=c.code_id AND l.concept_id=c.id)""",
        (code, list(ids)),
    )
    db.execute(
        """DELETE FROM legal_concept_embeddings c WHERE c.code_id=%s AND c.id=ANY(%s)
        AND NOT EXISTS(SELECT 1 FROM legal_generation_links l WHERE l.code=c.code_id AND l.concept_id=c.id)""",
        (code, list(ids)),
    )


def metadata(db, code, kind, node, meta):
    db.execute(
        """INSERT INTO legal_generation_state VALUES(%s,%s,%s,%s::jsonb)
        ON CONFLICT(code,kind,node) DO UPDATE SET meta=excluded.meta""",
        (code, kind, node, encode(meta)),
    )


class Publisher:
    def __init__(self, index, db):
        self.index, self.db = index, db
        self.writer = IndexWriter(index)

    def concepts(self, unit, values):
        code, node = unit["code"], unit["node"]
        removed = self.db.execute(
            "DELETE FROM legal_generation_links WHERE code=%s AND node=%s RETURNING concept_id",
            (code, node),
        ).fetchall()
        affected = {r["concept_id"] for r in removed}
        reused = 0
        for text in values:
            norm = normalize(text)
            uid = key(code, norm)
            p = dict(
                uid=uid,
                code=code,
                norm=norm,
                text=text,
                ids={unit["article"]},
                model=self.index.ai.space,
            )
            reused += int(bool(self.writer.concept(self.db, p)))
            uid = p["uid"]
            self.db.execute(
                "INSERT INTO legal_generation_links VALUES(%s,%s,%s,%s) ON CONFLICT DO NOTHING",
                (code, uid, node, unit["article"]),
            )
            affected.add(uid)
        project(self.db, code, affected)
        return reused

    def summary(self, unit, text):
        self.writer.summary(
            self.db,
            dict(
                uid=key(unit["code"], unit["node"]),
                code=unit["code"],
                article_id=unit["article"],
                article_title=unit["title"],
                point_id=unit["node"],
                point_label=unit["name"],
                source_node_ids=encode(unit["ids"]),
                context_node_ids=encode(unit["parents"]),
                source_text=unit["text"],
                context_text=unit["context"],
                model=self.index.ai.space,
                text=text,
            ),
        )
        return 0

    def reembed(self, unit):
        code, node = unit["code"], unit["node"]
        if unit["kind"] == "concepts":
            rows = self.db.execute(
                """SELECT c.id,c.concept AS text FROM legal_concept_embeddings c
                JOIN legal_generation_links l ON c.id=l.concept_id AND c.code_id=l.code
                WHERE l.code=%s AND l.node=%s""",
                (code, node),
            ).fetchall()
            table = "legal_concept_embeddings"
        else:
            rows = self.db.execute(
                """SELECT id,summary AS text FROM legal_normative_summary_embeddings
                  WHERE source_id=%s AND point_id=%s""",
                (code, node),
            ).fetchall()
            table = "legal_normative_summary_embeddings"
        if not rows:
            raise ValueError("Данные для эмбеддинга отсутствуют")
        for row in rows:
            vector = encode(self.index.ai.vector(row["text"]))
            self.db.execute(
                f"UPDATE {table} SET embedding=%s::vector,embedding_model=%s,updated_at=now() WHERE id=%s",
                (vector, self.index.ai.space, row["id"]),
            )
        return [r["text"] for r in rows]


def publish(index, method, unit, values, meta):
    code, kind, node = unit["code"], unit["kind"], unit["node"]
    with index.connect(write=True) as db:
        lock(db)
        previous = db.execute(
            "SELECT meta FROM legal_generation_state WHERE code=%s AND kind=%s AND node=%s",
            (code, kind, node),
        ).fetchone()
        if previous and previous["meta"].get("token") == meta["token"]:
            return previous["meta"]["result"]
        publisher = Publisher(index, db)
        if values is None:
            values = publisher.reembed(unit)
            reused = 0
            meta = {
                **(previous["meta"] if previous else {}),
                "token": meta["token"],
                "embedded": now(),
                "space": meta["space"],
            }
        else:
            reused = method.publish(publisher, unit, values)
        result = dict(values=values, reused=reused)
        metadata(db, code, kind, node, dict(meta, result=result))
        return result
