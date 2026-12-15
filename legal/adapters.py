"""Подключения к локальным сервисам. Существующие базы открываются для чтения."""
import json
import urllib.request
from .core import encode, cosine


class LocalAI:
    def __init__(self, settings):
        self.model = settings['model']
        self.space = settings['embedding_model']
        self.chat = settings['chat_url']
        self.embed = settings['embedding_url']

    @staticmethod
    def post(url, payload):
        req = urllib.request.Request(url, data=encode(payload).encode(),
                                     headers={'Content-Type':'application/json'})
        with urllib.request.urlopen(req, timeout=300) as response:
            return json.load(response)

    def vector(self, value):
        v = self.post(self.embed, {'text':value})['embedding']
        cosine(v,v)
        return v

    def json(self, instruction, data):
        result = self.post(self.chat, dict(model=self.model, temperature=0, messages=[
            dict(role='system',content=instruction), dict(role='user',content=encode(data))]))
        raw = result['choices'][0]['message']['content'].strip()
        return json.loads(raw.removeprefix('```json').removesuffix('```').strip())


class ExistingCorpus:
    def __init__(self, settings):
        self.settings = settings

    def retrieve(self, vector, space):
        import psycopg
        # Ближайшие понятия дают дополнительные статьи. Берём один пункт на статью.
        sql = """
        WITH concepts AS (
          SELECT concept,article_ids,1-(embedding <=> %(v)s::vector) AS score
          FROM legal_concept_embeddings WHERE embedding_model=%(m)s
          ORDER BY score DESC LIMIT 30
        ), refs AS (
          SELECT concept,score,jsonb_array_elements_text(article_ids) AS article_id FROM concepts
        ), points AS (
          SELECT DISTINCT ON (article_id) article_id,article_title,point_id,summary,
                 1-(embedding <=> %(v)s::vector) AS score
          FROM legal_normative_summary_embeddings WHERE embedding_model=%(m)s
          ORDER BY article_id,score DESC,point_id
        ), nearest AS (SELECT * FROM points ORDER BY score DESC LIMIT 50)
        SELECT article_id,article_title,point_id,summary,'summary',summary,score FROM nearest
        UNION ALL
        SELECT p.article_id,p.article_title,p.point_id,p.summary,'concept',r.concept,r.score
        FROM refs r JOIN points p USING(article_id)
        """
        with psycopg.connect(self.settings['postgres']) as conn:
            conn.read_only = True
            rows = conn.execute(sql, {'v':encode(vector),'m':space}).fetchall()
        return [dict(article=a,title=t or '',point=p,summary=s,kind=k,description=d,
                     score=float(v),external=True) for a,t,p,s,k,d,v in rows]

    def read(self, article):
        from neo4j import GraphDatabase
        c = self.settings
        query = """
        MATCH path=(a:Node {id:$article})-[:CONTAINS*0..20]->(n:Node)
        WHERE trim(coalesce(n.content,'')) <> ''
        RETURN n.id AS point, n.content AS original
        ORDER BY [e IN relationships(path) | coalesce(e.order,0)], n.id
        """
        with GraphDatabase.driver(c['uri'], auth=(c['user'], c['password'])) as driver:
            with driver.session(database=c['database']) as session:
                return session.execute_read(lambda tx: tx.run(query,article=article).data())
