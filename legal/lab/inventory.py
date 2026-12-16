from collections import Counter

from ..sources import SOURCES

GRAPH = """MATCH (n:Node) WHERE n.level IN ['art','p','a','abz','sp','subp']
 AND n.id STARTS WITH $prefix
 RETURN DISTINCT n.id AS id,n.level AS level,
 trim(coalesce(n.content,''))<>'' AS has_text"""


def inventory(corpus, code):
    nodes = corpus.nav.graph.execute_query(GRAPH, dict(prefix=code + ":art-"))
    concepts = corpus.index.rows(
        """SELECT embedding_model AS model,article_ids
        FROM legal_concept_embeddings WHERE code_id=%s""",
        code,
    )
    summaries = corpus.index.rows(
        """SELECT embedding_model AS model,article_id,point_id,source_node_ids
        FROM legal_normative_summary_embeddings WHERE source_id=%s AND article_id LIKE '%%:art-%%'""",
        code,
    )
    return coverage(nodes, concepts, summaries, code, corpus.index.ai.space)


def coverage(nodes, concepts, summaries, code, active):
    articles = {n["id"] for n in nodes if n["level"] == "art"}
    points = {n["id"] for n in nodes if n["level"] in ("p", "sp", "subp")}
    paragraphs = {n["id"] for n in nodes if n["level"] in ("a", "abz")}
    fragments = {n["id"] for n in nodes if n["level"] != "art" and n["has_text"]}
    linked = {i for c in concepts for i in c["article_ids"]}
    summarized = {r["article_id"] for r in summaries}
    covered = {r["point_id"] for r in summaries}
    for row in summaries:
        covered.update(row["source_node_ids"] or [])
    return dict(
        code=code,
        name=SOURCES[code].name,
        articles=len(articles),
        points=len(points),
        paragraphs=len(paragraphs),
        fragments=len(fragments),
        concepts=len(concepts),
        summaries=len(summaries),
        active=active,
        models={
            kind: dict(Counter(r["model"] for r in rows))
            for kind, rows in [("concepts", concepts), ("summaries", summaries)]
        },
        missingConcepts=sorted(articles - linked),
        missingSummaries=sorted(articles - summarized),
        missingParts=sorted(fragments - covered),
    )
