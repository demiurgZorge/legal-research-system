"""Параметризованные запросы из LegalNavigatorTools."""

NODE = """
MATCH (n:Node {id: $id})
WHERE n.id STARTS WITH $source_prefix
OPTIONAL MATCH p = (n)<-[:CONTAINS*1..12]-(ancestor:Node)
WITH n, p ORDER BY length(p) DESC LIMIT 1

CALL (n) {
    MATCH path = (n)-[:CONTAINS*1..12]->(part:Node)
    WHERE n.level = 'art' AND part.level = $part_level
    WITH part, path
    ORDER BY [rel IN relationships(path) | coalesce(rel.order, 0)], part.id
    RETURN collect({
        id: part.id,
        name: coalesce(part.name, part.title, part.id),
        content: coalesce(part.content, '')
    }) AS parts
}

RETURN n.id AS id,
       coalesce(n.name, n.title, n.id) AS name,
       n.level AS level,
       CASE
           WHEN size(parts) > 0
                AND any(part IN parts WHERE trim(part.content) <> '')
           THEN reduce(
               txt = '',
               part IN parts |
               CASE
                   WHEN trim(part.content) = '' THEN txt
                   ELSE txt + CASE WHEN txt = '' THEN '' ELSE '\n\n' END
                        + part.name + '\n' + part.content
               END
           )
           ELSE n.content
       END AS content,
       parts AS parts,
       CASE
           WHEN p IS NULL
           THEN [coalesce(n.name, n.title, n.id)]
           ELSE [x IN reverse(nodes(p)) |
                 coalesce(x.name, x.title, x.id)]
       END AS path
"""

OUTLINE = """
MATCH (n:Node)
WHERE n.id STARTS WITH $source_prefix
  AND n.level IN ['sec', 'subsec', 'ch']
OPTIONAL MATCH (parent:Node)-[rel:CONTAINS]->(n)
WHERE parent.level IN ['sec', 'subsec', 'ch']
  AND parent.id STARTS WITH $source_prefix
RETURN n.id AS id,
       coalesce(n.name, n.title, n.id) AS name,
       n.level AS level,
       parent.id AS parent_id,
       coalesce(rel.order, n.order, 0) AS sort_order
"""

ROOTS = """
MATCH (n:Node)
WHERE n.id STARTS WITH $source_prefix
  AND n.level = 'sec'
  AND NOT EXISTS { MATCH (:Node)-[:CONTAINS]->(n) }
RETURN n.id AS id,
       coalesce(n.name, n.title, n.id) AS name,
       n.level AS level
ORDER BY n.order, n.id
LIMIT $limit
"""

SECTIONS = """
MATCH (n:Node)
WHERE n.id STARTS WITH $source_prefix AND n.level = 'sec'
RETURN n.id AS id,
       coalesce(n.name, n.title, n.id) AS name,
       n.level AS level
ORDER BY n.order, n.id
LIMIT $limit
"""

COUNTS = """
MATCH (n:Node)
RETURN count(n) AS nodes,
       count(CASE
           WHEN n.id STARTS WITH $source_prefix
            AND n.level = 'art'
           THEN 1 END) AS articles
"""

CHILDREN = """
MATCH (parent:Node {id: $id})-[r:CONTAINS]->(n:Node)
WHERE n.id STARTS WITH $source_prefix
RETURN n.id AS id,
       coalesce(n.name, n.title, n.id) AS name,
       n.level AS level
ORDER BY coalesce(r.order, n.order, 0), n.id
LIMIT $limit
"""

REFERENCES_OUT = """
MATCH (a:Node {id: $id})-[:REFERENCES]->(b:Node)
RETURN a.id AS source_id, b.id AS target_id
ORDER BY b.id LIMIT $limit
"""

REFERENCES_IN = """
MATCH (a:Node)-[:REFERENCES]->(b:Node {id: $id})
RETURN a.id AS source_id, b.id AS target_id
ORDER BY a.id LIMIT $limit
"""

BY_NUMBER = """
MATCH (n:Node)
WHERE n.id IN $article_ids AND n.level = 'art'
RETURN n.id AS id, coalesce(n.name, n.title, n.id) AS title
ORDER BY n.id
"""

CATALOG = """
MATCH (a:Node)
WHERE a.level = 'art' AND a.id STARTS WITH $source_prefix
OPTIONAL MATCH (chapter:Node)-[:CONTAINS*1..5]->(a)
WHERE chapter.level = 'ch'
WITH a, collect(DISTINCT
    coalesce(chapter.name, chapter.title, '')) AS chapters
RETURN a.id AS id,
       coalesce(a.name, a.title, a.id) AS title,
       chapters
"""

CONTENT = """
MATCH (parent:Node)-[:CONTAINS]->(child:Node)
WHERE any(prefix IN $source_prefixes
          WHERE parent.id STARTS WITH prefix)
UNWIND [parent, child] AS node
WITH DISTINCT node
WHERE any(word IN $query_words
          WHERE coalesce(node.content, '') CONTAINS word)
RETURN node.id AS id,
       node.content AS content,
       coalesce(node.name, node.title, node.id) AS title
"""

ARTICLE_LINKS = """
MATCH (article:Node {id: $id})-[:CONTAINS*0..8]->(a:Node)-[:REFERENCES]->(b:Node)
WHERE b.id CONTAINS ':art-'
RETURN DISTINCT a.id AS source_id, b.id AS target_id
ORDER BY target_id, source_id LIMIT 200
"""
