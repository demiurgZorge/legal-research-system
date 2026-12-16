"""Read-only projections over the existing graph and pgvector indexes."""

from ..values import encode

CONCEPT = "id::text AS id, concept, article_ids, code_id AS code, embedding_model AS model"
SUMMARY = (
    "id::text AS id, article_id, point_id, summary, source_id AS code, embedding_model AS model"
)


class Catalog:
    def __init__(self, corpus):
        self.corpus = corpus
        self.rows = corpus.index.rows

    def concepts(self, ids, model=None):
        if not ids:
            return []
        return self.rows(
            f"""SELECT {CONCEPT} FROM legal_concept_embeddings
            WHERE article_ids ?| %s::text[] AND (%s::text IS NULL OR embedding_model=%s)
            ORDER BY concept,id""",
            list(ids),
            model,
            model,
        )

    def summaries(self, ids, model=None):
        if not ids:
            return []
        return self.rows(
            f"""SELECT {SUMMARY},source_node_ids,source_text
            FROM legal_normative_summary_embeddings WHERE article_id=ANY(%s)
            AND (%s::text IS NULL OR embedding_model=%s) ORDER BY point_id,id""",
            list(ids),
            model,
            model,
        )

    def article_concepts(self, article):
        from ..generation.storage import ready

        rows = self.concepts([article])
        code = article.split(":")[0]
        with self.corpus.index.connect() as db:
            if rows and ready(db, code):
                links = db.execute(
                    """SELECT concept_id,array_agg(node ORDER BY node) AS nodes
                    FROM legal_generation_links WHERE code=%s AND article=%s GROUP BY concept_id""",
                    (code, article),
                ).fetchall()
                by_id = {r["concept_id"]: r["nodes"] for r in links}
                for row in rows:
                    row["node_ids"] = by_id.get(row["id"], [])
        return rows

    def article(self, article):
        data = self.corpus.call("get_text", dict(node_id=article))
        if not data.get("text"):
            raise ValueError("Текст статьи не найден. Проверьте кодекс и номер.")
        return dict(
            article=article,
            title=self.corpus.nav.titles([article]).get(article, article),
            text=data["text"],
            concepts=self.article_concepts(article),
            summaries=self.summaries([article]),
        )

    def inspect(self, kind, key):
        concept = kind == "concept"
        table = "legal_concept_embeddings" if concept else "legal_normative_summary_embeddings"
        fields = CONCEPT if concept else SUMMARY + ",source_text,source_node_ids"
        rows = self.rows(
            f"SELECT {fields}, embedding::text AS vector FROM {table} WHERE id::text=%s", key
        )
        if not rows:
            raise ValueError("Запись индекса не найдена")
        row = rows[0]
        vector = row.pop("vector")
        links = row["article_ids"] if concept else [row["article_id"]]
        related = self.concepts(links)
        nearby = {}
        for name, columns, relation in [
            ("concept", CONCEPT, "legal_concept_embeddings"),
            ("summary", SUMMARY, "legal_normative_summary_embeddings"),
        ]:
            if not concept and name == "concept":
                continue
            exclusion = ""
            params = [vector, row["model"]]
            if kind == name:
                exclusion = "AND id::text<>%s" if concept else "AND article_id<>%s"
                params.append(key if concept else row["article_id"])
            nearby[name] = self.rows(
                f"""SELECT {columns}, embedding <=> %s::vector AS distance
              FROM {relation} WHERE embedding_model=%s {exclusion}
              ORDER BY distance,id LIMIT 15""",
                *params,
            )
        return dict(
            item=row,
            titles=self.corpus.nav.titles(links),
            nearby=nearby,
            related=[r for r in related if not concept or r["id"] != key],
        )

    def menu(self, ids, model, vector):
        if not ids:
            return {}
        rows = self.rows(
            """SELECT DISTINCT ON(article_id) article_id,point_id,summary
          FROM legal_normative_summary_embeddings WHERE article_id=ANY(%s) AND embedding_model=%s
          ORDER BY article_id,embedding <=> %s::vector,point_id""",
            ids,
            model,
            encode(vector),
        )
        return {r["article_id"]: r for r in rows}
