from .ranking import rank


def search_pool(archive, ai, external, queries, code, events=None, *, practice=None):
    groups = []
    for query in queries:
        vector = ai.vector(query)
        if practice is not None and query == queries[0]:
            from ..practice.search import search

            practice.extend(search(external.index, code, vector=vector, limit=5))
        hits = archive.retrieve(vector, ai.space)
        if code:
            hits = [h for h in hits if h["article"].startswith(code + ":")]
        if external:
            hits.extend(
                external.retrieve(vector, ai.space, code)
                if code
                else external.retrieve(vector, ai.space)
            )
        if events is not None:
            events.append(
                dict(
                    query=query,
                    counts={k: sum(h["kind"] == k for h in hits) for k in ("concept", "summary")},
                )
            )
        groups.append(hits)
    if external and hasattr(external, "lexical"):
        for query in queries[1:] or queries:
            titles = external.lexical(query, code)
            if events is not None:
                events.append(dict(query=query, counts={"title": len(titles)}))
            groups.append(titles)
    return rank(groups)
