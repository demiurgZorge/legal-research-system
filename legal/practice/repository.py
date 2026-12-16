"""Документ и все его производные заменяются одной транзакцией PostgreSQL."""

from ..values import cosine, digest, encode

DDL = (
    """CREATE TABLE IF NOT EXISTS practice_documents(
        id text PRIMARY KEY, revision text NOT NULL, model text NOT NULL,
        body jsonb NOT NULL, updated_at timestamptz DEFAULT now())""",
    """CREATE TABLE IF NOT EXISTS practice_positions(
        id text PRIMARY KEY, document text REFERENCES practice_documents(id) ON DELETE CASCADE,
        nodes text[] NOT NULL, body jsonb NOT NULL)""",
    """CREATE TABLE IF NOT EXISTS practice_vectors(
        position_id text REFERENCES practice_positions(id) ON DELETE CASCADE,
        passage text NOT NULL, embedding vector NOT NULL)""",
    "CREATE INDEX IF NOT EXISTS practice_position_idx ON practice_vectors(position_id)",
    "CREATE INDEX IF NOT EXISTS practice_nodes_idx ON practice_positions USING gin(nodes)",
)


def installed(db):
    return bool(db.execute("SELECT to_regclass('practice_documents') AS t").fetchone()["t"])


def current(db, key):
    return db.execute(
        "SELECT revision,body->>'title' AS title FROM practice_documents WHERE id=%s", (key,)
    ).fetchone()


class Library:
    def __init__(self, corpus):
        self.index = corpus.index
        self.graph = corpus.nav.graph

    def preview(self, doc):
        if doc.nodes:
            rows = self.graph.execute_query(
                "MATCH (n:Node) WHERE n.id IN $ids RETURN DISTINCT n.id AS id",
                {"ids": doc.nodes},
            )
            missing = set(doc.nodes) - {r["id"] for r in rows}
            if missing:
                raise ValueError(
                    "Нет в графе. Перенесите в references или исправьте · "
                    + ", ".join(sorted(missing)[:8])
                )
        with self.index.connect() as db:
            old = current(db, doc.id) if installed(db) else None
        model = self.index.ai.space
        payload = doc.model_dump()
        payload["positions"].sort(key=lambda p: p["id"])
        revision = digest([payload, model])
        return dict(
            previous=old,
            revision=revision,
            model=model,
            duplicate=bool(old and old["revision"] == revision),
            token=digest([old, revision]),
            nodes=len(doc.nodes),
            vectors=sum(len(p.passages()) for p in doc.positions),
        )

    def save(self, doc, token):
        plan = self.preview(doc)
        if plan["token"] != token:
            raise ValueError("Документ или индекс изменился. Повторите проверку.")
        if plan["duplicate"]:
            return plan
        vectors = {}
        for pos in doc.positions:
            for text in pos.passages():
                if text not in vectors:
                    vector = self.index.ai.vector(text)
                    cosine(vector, vector)
                    vectors[text] = vector
        if len({len(v) for v in vectors.values()}) != 1:
            raise ValueError("Различная размерность эмбеддингов")
        with self.index.connect(write=True) as db:
            db.execute("SELECT pg_advisory_xact_lock(617309143)")
            if not installed(db):
                for sql in DDL:
                    db.execute(sql)
            if current(db, doc.id) != plan["previous"]:
                raise ValueError("Состав индекса изменился. Повторите проверку.")
            db.execute("DELETE FROM practice_documents WHERE id=%s", (doc.id,))
            db.execute(
                """INSERT INTO practice_documents(id,revision,model,body)
                VALUES(%s,%s,%s,%s::jsonb)""",
                (
                    doc.id,
                    plan["revision"],
                    plan["model"],
                    encode(doc.model_dump(exclude={"positions"})),
                ),
            )
            for pos in doc.positions:
                key = doc.id + "/" + pos.id
                db.execute(
                    "INSERT INTO practice_positions VALUES(%s,%s,%s::text[],%s::jsonb)",
                    (key, doc.id, pos.nodes, encode(pos.model_dump())),
                )
                for text in pos.passages():
                    db.execute(
                        "INSERT INTO practice_vectors VALUES(%s,%s,%s::vector)",
                        (key, text, encode(vectors[text])),
                    )
        return plan

    def catalog(self):
        with self.index.connect() as db:
            if not installed(db):
                return []
            return db.execute("""SELECT d.body,d.model,count(p.id) AS total FROM practice_documents d
                JOIN practice_positions p ON p.document=d.id GROUP BY d.id ORDER BY d.updated_at DESC""").fetchall()

    def document(self, key):
        rows = self.index.rows(
            """SELECT d.body,p.body AS position FROM practice_documents d
            JOIN practice_positions p ON p.document=d.id WHERE d.id=%s ORDER BY p.id""",
            key,
        )
        if not rows:
            raise ValueError("Документ не найден")
        return dict(rows[0]["body"], positions=[r["position"] for r in rows])
