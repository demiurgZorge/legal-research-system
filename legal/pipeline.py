"""Граница CSV. Генератор и загрузчик обмениваются обычными словарями."""
import csv
import hashlib
import io
import json
from .context.manager import ContextManager
from .values import encode
from .generation.normalize import normalize
from .agent.prompts import METHOD
from .sources import source_from_node_id

FIELDS = {
    'concepts': 'concept node_id'.split(),
    'summaries': ('summary_id source_id article_id article_title point_id point_label summary '
                  'context_node_ids context_text source_node_ids source_text').split(),
}


def sha(value):
    return hashlib.sha256(value.encode()).hexdigest()


def key(code, value):
    return sha(code + chr(0) + value)


class Csv:
    @staticmethod
    def dump(kind, rows):
        buf = io.StringIO(newline='')
        writer = csv.DictWriter(buf, FIELDS[kind])
        writer.writeheader()
        writer.writerows(rows)
        return buf.getvalue()

    @staticmethod
    def load(kind, content):
        reader = csv.DictReader(io.StringIO(content.lstrip('\ufeff'), newline=''))
        required = {'concept','node_id'} if kind=='concepts' else {
            'source_id','article_id','point_id','summary','source_text','source_node_ids'}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError('Проверьте заголовки CSV и разделитель (запятая)')
        return list(reader)


class Extract:
    def __init__(self, ai, corpus):
        self.ai, self.corpus = ai, corpus

    def generate(self, node_id):
        code = source_from_node_id(node_id).id
        article = ':'.join(node_id.split(':')[:2])
        if not article.startswith(code+':art-'):
            raise ValueError('Выберите статью или пункт')
        data = self.corpus.call('get_text',dict(node_id=node_id))
        if not data.get('text'):
            raise ValueError('Нет исходного текста')
        meta = self.corpus.call('get_node',dict(node_id=article)).get('node',{})
        title = meta.get('name') or article
        result,_ = ContextManager(self.ai).json('Создание CSV',METHOD,dict(title=title,text=data['text']))
        if not isinstance(result['concepts'],list) or not isinstance(result['summary'],str):
            raise ValueError('Ответ модели не соответствует формату')
        return dict(concepts=[dict(concept=c,node_id=node_id) for c in result['concepts']
                              if isinstance(c,str) and c.strip()],
            summaries=[dict(summary_id=key(code,node_id),source_id=code,article_id=article,
                article_title=title,point_id=node_id,point_label=node_id,summary=result['summary'],
                source_node_ids=encode([node_id]),source_text=data['text'],
                context_node_ids='[]',context_text='')])


def prepare(kind, rows):
    grouped = {}
    for row in rows:
        article = row['node_id' if kind=='concepts' else 'article_id'].strip()
        code = source_from_node_id(article).id
        node = article
        if kind=='concepts':
            article=':'.join(node.split(':')[:2])
        branch=kind=='summaries' and row.get('point_id')==article and article.startswith((code+':sec-',code+':subsec-',code+':ch-'))
        if not branch and (not article.startswith(code+':art-') or article.count(':')!=1):
            raise ValueError('Ожидался ID статьи')
        if kind=='concepts':
            text = row['concept'].strip()
            norm = normalize(text)
            if not norm:
                raise ValueError('Пустое понятие')
            item = grouped.setdefault(key(code,norm),dict(code=code,norm=norm,text=text,ids=set(),nodes=set()))
            item["nodes"].add(node)
            item['ids'].add(article)
        else:
            point = row['point_id'].strip()
            text = ' '.join(row['summary'].split())
            if (row['source_id']!=code or not text or
                    (point!=article and not point.startswith(article+':'))):
                raise ValueError('Проверьте ID и резюме')
            uid = key(code,point)
            if uid in grouped:
                raise ValueError('Повтор ID пункта')
            item = dict(row,code=code,text=text,article_id=article,point_id=point)
            for field in ('source_node_ids','context_node_ids'):
                values = json.loads(row.get(field) or '[]')
                if not isinstance(values,list) or not all(isinstance(v,str) for v in values):
                    raise ValueError('Ожидается JSON-массив ID')
                item[field] = encode(values)
            grouped[uid] = item
    return grouped


class IndexWriter:
    def __init__(self, index):
        self.index = index

    def write(self, kind, rows):
        items = prepare(kind,rows)
        with self.index.connect(write=True) as db:
            from .generation.storage import initialize, metadata
            for code in {item['code'] for item in items.values()}:
                initialize(db,code)
            for uid, item in items.items():
                item.update(uid=uid,model=self.index.ai.space)
                if kind=='concepts':
                    self.concept(db,item)
                    for node in item['nodes']:
                        db.execute("""INSERT INTO legal_generation_links VALUES(%s,%s,%s,%s)
                            ON CONFLICT DO NOTHING""",(item['code'],item['uid'],node,':'.join(node.split(':')[:2])))
                        metadata(db,item['code'],kind,node,dict(source='csv'))
                else:
                    self.summary(db,item)
                    metadata(db,item['code'],kind,item['point_id'],dict(source='csv'))
        return len(items)

    def concept(self, db, p):
        # Older importers could generate a different ID for the same normalized term.
        old = db.execute("""SELECT id,embedding_model,article_ids FROM legal_concept_embeddings
            WHERE code_id=%(code)s AND (id=%(uid)s OR normalized_concept=%(norm)s)
            ORDER BY (id=%(uid)s) DESC,id LIMIT 1 FOR UPDATE""",p).fetchone()
        if old:
            p['uid'] = old['id']
        p['ids'] = encode(sorted(p['ids'] | set(old['article_ids'] if old else [])))
        if old and old['embedding_model']==p['model']:
            db.execute("""UPDATE legal_concept_embeddings SET article_ids=%(ids)s::jsonb,
                updated_at=now() WHERE id=%(uid)s""",p)
            return True
        p['v'] = encode(self.index.ai.vector(p['text']))
        db.execute("""INSERT INTO legal_concept_embeddings
            (id,code_id,concept,normalized_concept,article_ids,embedding,embedding_model)
            VALUES (%(uid)s,%(code)s,%(text)s,%(norm)s,%(ids)s::jsonb,%(v)s::vector,%(model)s)
            ON CONFLICT(id) DO UPDATE SET article_ids=excluded.article_ids,
            embedding=excluded.embedding,embedding_model=excluded.embedding_model,updated_at=now()""",p)

    def summary(self, db, p):
        p.update(hash=sha(p['text']),v=encode(self.index.ai.vector(p['text'])))
        for field in ('article_title','point_label','context_text','source_text'):
            p[field] = p.get(field) or ''
        db.execute("""INSERT INTO legal_normative_summary_embeddings
            (id,source_id,article_id,article_title,point_id,point_label,summary,summary_hash,
             context_node_ids,context_text,source_node_ids,source_text,embedding,embedding_model)
            VALUES (%(uid)s,%(code)s,%(article_id)s,%(article_title)s,%(point_id)s,%(point_label)s,
             %(text)s,%(hash)s,%(context_node_ids)s::jsonb,%(context_text)s,%(source_node_ids)s::jsonb,
             %(source_text)s,%(v)s::vector,%(model)s)
            ON CONFLICT(source_id,point_id) DO UPDATE SET
            summary=excluded.summary,summary_hash=excluded.summary_hash,article_title=excluded.article_title,
            article_id=excluded.article_id,point_label=excluded.point_label,
            source_node_ids=excluded.source_node_ids,source_text=excluded.source_text,
            context_node_ids=excluded.context_node_ids,context_text=excluded.context_text,
            embedding=excluded.embedding,embedding_model=excluded.embedding_model,updated_at=now()""",p)
