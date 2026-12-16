from ..sources import get_source
from ..values import digest
from .methods import METHODS
from .storage import initialize, lock, project, ready


def records(db, code, kind, origins=None):
    initialized = ready(db, code)
    if kind == "concepts":
        links = (
            """SELECT concept_id,node FROM legal_generation_links WHERE code=%s"""
            if initialized
            else """
        SELECT id AS concept_id,jsonb_array_elements_text(article_ids) AS node FROM legal_concept_embeddings WHERE code_id=%s"""
        )
        rows = db.execute(
            f"""SELECT c.id,l.node,c.concept AS text,c.embedding_model AS space,c.updated_at::text AS stamp
        FROM legal_concept_embeddings c JOIN ({links}) l ON l.concept_id=c.id
        WHERE c.code_id=%s ORDER BY l.node,c.id""",
            (code, code),
        ).fetchall()
    else:
        rows = db.execute(
            """SELECT id,point_id AS node,summary AS text,embedding_model AS space,updated_at::text AS stamp
        FROM legal_normative_summary_embeddings WHERE source_id=%s ORDER BY point_id""",
            (code,),
        ).fetchall()
    if origins is None:
        origins = states(db, code, kind) if initialized else {}
    for row in rows:
        meta = origins.get(row["node"], {})
        row.update(version=meta.get("version"), job=meta.get("job"), model=meta.get("model"))
    return rows


def states(db, code, kind):
    return {
        r["node"]: r["meta"]
        for r in db.execute(
            "SELECT node,meta FROM legal_generation_state WHERE code=%s AND kind=%s", (code, kind)
        ).fetchall()
    }


def matches(row, data):
    node = data.get("node", "").strip()
    return (
        (not node or row["node"] == node or row["node"].startswith(node + ":"))
        and all(
            not data.get(k) or str(row[k]) == str(data[k])
            for k in ("version", "job", "space", "model")
        )
        and data.get("text", "").casefold() in row["text"].casefold()
    )


def selection(db, data):
    code = get_source(data["code"]).id
    kind = data["kind"]
    if kind not in METHODS:
        raise ValueError("Выберите вид результата")
    items = records(db, code, kind)
    ids = set(data.get("selected", []))
    selected = []
    for row in items:
        row["key"] = digest([code, kind, row["id"], row["node"]])
        if matches(row, data) and (not ids or row["key"] in ids):
            selected.append(row)
    keys = {s["key"] for s in selected}
    retained = {r["id"] for r in items if r["key"] not in keys}
    return dict(
        rows=selected,
        count=len(selected),
        vectors=len({r["id"] for r in selected} - retained),
        token=digest([code, kind, selected, sorted(retained)]),
    )


def remove(index, data):
    code, kind = data["code"], data["kind"]
    with index.connect(write=True) as db:
        lock(db)
        plan = selection(db, data)
        if not plan["count"] or plan["token"] != data.get("token") or data.get("confirm") != code:
            raise ValueError("Проверьте выбор и подтвердите удаление повторно")
        initialize(db, code)
        nodes = list({r["node"] for r in plan["rows"]})
        ids = list({r["id"] for r in plan["rows"]})
        if kind == "concepts":
            db.execute(
                """DELETE FROM legal_generation_links l USING unnest(%s::text[],%s::text[]) AS x(id,node)
                WHERE code=%s AND concept_id=x.id AND l.node=x.node""",
                ([r["id"] for r in plan["rows"]], [r["node"] for r in plan["rows"]], code),
            )
            project(db, code, ids)
            db.execute(
                """UPDATE legal_generation_state SET meta=meta-'result'-'token'
                WHERE code=%s AND kind='concepts' AND node=ANY(%s)""",
                (code, nodes),
            )
        else:
            db.execute(
                "DELETE FROM legal_normative_summary_embeddings WHERE source_id=%s AND id=ANY(%s)",
                (code, ids),
            )
        db.execute(
            """DELETE FROM legal_generation_state s WHERE code=%s AND kind=%s AND node=ANY(%s)
              AND (kind<>'concepts' OR NOT EXISTS(
                 SELECT 1 FROM legal_generation_links l WHERE l.code=s.code AND l.node=s.node))""",
            (code, kind, nodes),
        )
        return dict(deleted=plan["count"])
