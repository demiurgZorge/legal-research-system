"""Только прочитанные тексты и строки приложений могут стать источниками."""


def read_source(store, corpus, node_id, external):
    if external:
        if hasattr(corpus, "call"):
            result = corpus.call("get_text", {"node_id": node_id})
            if result.get("status") == "ERROR":
                raise RuntimeError(result.get("error_type", "get_text"))
            text = result.get("text", "")
            if not text.strip():
                return []
            return [dict(article=":".join(node_id.split(":")[:2]), point=node_id, original=text)]
        return [dict(article=node_id, **r) for r in corpus.read(node_id)]
    rows = store.read(node_id)
    if not rows:
        rows = store.read_point(node_id)
    return [dict(r, article=r.get("article", node_id)) for r in rows if r["original"].strip()]


def merge(existing, additions):
    sources = {r["point"]: r for r in existing}
    for row in additions:
        sources.setdefault(row["point"], row)
    return list(sources.values())


def table_sources(result):
    if result.get("status") != "ok":
        return []
    rows = result.get("rows", result.get("matches", []))
    sources = []
    for row in rows:
        table = row.get("table_number", result.get("table_number"))
        label = f"Приложение {result['appendix_number']}, таблица {table}"
        article = f"nk:appendix-{result['appendix_number']}:table-{table}"
        point = f"{article}:row-{row['row_number']}"
        text = " | ".join(row.get("cells", row.get("row", [])))
        if text.strip(" |"):
            sources.append(
                dict(
                    article=article,
                    point=point,
                    original=text,
                    title=f"{label}, строка {row['row_number']}",
                )
            )
    return sources
