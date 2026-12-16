"""Статический граф и два независимых индекса."""
import json
from .values import encode
from .sources import SOURCES, get_source
from .navigation import Navigation
from .diagnostics import inspect_index


class Graph:
    def __init__(self, cfg):
        self.cfg = cfg

    def execute_query(self, statement, parameters):
        from neo4j import GraphDatabase
        c = self.cfg
        with GraphDatabase.driver(c['uri'], auth=(c['user'], c['password'])) as driver:
            with driver.session(database=c['database']) as session:
                return session.execute_read(lambda tx: tx.run(statement, parameters).data())


class Index:
    def __init__(self, cfg, ai):
        self.dsn = cfg['postgres'].replace('postgresql+psycopg2://', 'postgresql://')
        self.ai = ai

    def connect(self, write=False):
        import psycopg
        from psycopg.rows import dict_row
        conn = psycopg.connect(self.dsn, row_factory=dict_row, connect_timeout=8)
        conn.read_only = not write
        return conn

    def rows(self, sql, *params):
        with self.connect() as conn:
            return conn.execute(sql, params).fetchall()

    def texts(self, ids):
        if not ids or not self.rows("SELECT to_regclass('gk_articles') AS t")[0]['t']:
            return {}
        return {r['id']: r for r in self.rows(
            'SELECT id,text,path FROM gk_articles WHERE id=ANY(%s)', ids)}

    def concepts(self, vector, codes, limit=15, *, model=None):
        return self.rows("""
            SELECT id AS concept_id,code_id,concept,article_ids,embedding <=> %s::vector AS distance
            FROM legal_concept_embeddings WHERE code_id=ANY(%s) AND embedding_model=%s
            ORDER BY distance,id LIMIT %s""", encode(vector), codes, self.ai.space if model is None else model, limit)

    def summaries(self, vector, codes, limit=50, *, model=None):
        return self.rows("""
            SELECT * FROM (SELECT DISTINCT ON(article_id)
                article_id,article_title,point_id,summary,embedding <=> %s::vector AS distance
                FROM legal_normative_summary_embeddings
                WHERE source_id=ANY(%s) AND embedding_model=%s AND article_id LIKE '%%:art-%%'
                ORDER BY article_id,distance,point_id) AS best
            ORDER BY distance,article_id LIMIT %s""", encode(vector), codes, self.ai.space if model is None else model, limit)

    def concept_articles(self, concept_id, source_id):
        return self.rows("""SELECT id AS concept_id,code_id,concept,article_ids
            FROM legal_concept_embeddings WHERE id=%s AND code_id=%s""",
            concept_id, get_source(source_id).id)

    def appendix(self, name, args):
        from sqlalchemy import create_engine
        from .appendix import build_appendix_tools
        engine = create_engine('postgresql+psycopg://', creator=self._appendix_connection)
        try:
            tools = {f.__name__:f for f in build_appendix_tools(engine)}
            return json.loads(tools[name](**args))
        finally:
            engine.dispose()

    def _appendix_connection(self):
        import psycopg
        return psycopg.connect(self.dsn, options='-c default_transaction_read_only=on')


def scope(code):
    return [get_source(code).id] if code else list(SOURCES)


def hit(article, kind, title, description, score, point=None):
    return dict(article=article, point=point or article, kind=kind, title=title or article,
                description=description, summary=description if kind=='summary' else '',
                score=score, external=True)


class ExistingCorpus:
    @property
    def supports_practice(self):
        return bool(self.index.dsn)

    def __init__(self, settings, ai):
        self.index = Index(settings, ai)
        self.nav = Navigation(Graph(settings), self.index)

    def article_links(self, node_id):
        from .cypher import ARTICLE_LINKS
        return self.nav.graph.execute_query(ARTICLE_LINKS, {"id": node_id})

    def call(self, name, args):
        if name in ('get_toc','list_children','get_node','get_text','get_references','find_articles'):
            return json.loads(getattr(self.nav,name)(**args))
        if name in ('get_appendix_tables','get_appendix_table','search_appendix_rows'):
            return self.index.appendix(name,args)
        if name == 'get_concept_articles':
            return self.index.concept_articles(**args)
        if name == 'index_info':
            return inspect_index(self.index, args['kind'], scope(args.get('source_id')))
        if name not in ('concepts','summaries'):
            raise ValueError('Неизвестный инструмент')
        codes = scope(args.get('source_id'))
        v = self.index.ai.vector(args['query'])
        model = args.get('model')
        if model is not None:
            # Только разовый ручной поиск. Настройки чата и записи не меняются.
            report = inspect_index(self.index, name, codes, len(v))
            if not any(r['model']==model and r['code'] in codes and r['dim']==len(v)
                       for r in report['groups']):
                raise ValueError('Нет такой метки с подходящей размерностью')
        return getattr(self.index,name)(v,codes,model=model)

    def retrieve(self, vector, space, code=None):
        codes = scope(code)
        rows = self.index.summaries(vector,codes)
        hits = [hit(r['article_id'],'summary',r['article_title'],r['summary'],
                    1-r['distance'],r['point_id']) for r in rows]
        for c in self.index.concepts(vector,codes):
            for article in c['article_ids']:
                if article.split(':')[0] in codes:
                    hits.append(hit(article,'concept',article,c['concept'],1-c['distance']))
        return hits

    def lexical(self, query, code):
        result = self.call('find_articles',dict(query=query,sources=scope(code),limit=12))
        if result['status']=='ERROR':
            raise RuntimeError(result['error_type'])
        return [hit(r['id'].split(':p-')[0].split(':a-')[0],'title',r['title'],r['title'],-i)
                for i,r in enumerate(result.get('articles',[]))]

    def read(self, article):
        data = self.call('get_text',dict(node_id=article))
        if data['status']=='ERROR':
            raise RuntimeError(data['error_type'])
        return [dict(point=article,original=data['text'])] if data['status']=='ok' else []
