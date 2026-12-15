import unittest
from unittest.mock import Mock
from legal.core import Archive, investigate, PICK, ANSWER
from legal.corpus import ExistingCorpus, scope
from legal.sources import SOURCES
from legal.pipeline import Csv, Extract, prepare
from legal.service import Service
from legal.settings import convert


class Graph:
    def execute_query(self, query, params):
        if 'article_ids' in params:
            return [dict(id=k,title='Договор') for k in params['article_ids']]
        if 'part_level' in params:
            return [dict(id=params['id'],level='art',name='Срок',path=['Срок'],
                         parts=[dict(id=params['id']+':p-1',name='1',content='Пять дней')])]
        if 'RETURN a.id' in query:
            return [dict(id=params['source_prefix']+'art-1',title='Срок',chapters=[])]
        return []


class CorpusTests(unittest.TestCase):
    def setUp(self):
        self.ai = Mock(model='test',space='test')
        self.ai.decide.return_value = {"content":"Проверено"}
        self.ai.vector.return_value = [1,0]
        self.store = Archive(':memory:')
        self.addCleanup(self.store.db.close)
        self.c = ExistingCorpus(dict(postgres=''), self.ai)
        self.c.nav.graph = Graph()
        self.c.index.texts = Mock(return_value={})
        self.c.index.concepts = Mock(return_value=[
            dict(concept='договор',distance=0.11,article_ids=['sk:art-2'])])
        self.c.index.summaries = Mock(return_value=[
            dict(article_id='sk:art-1',article_title='Срок',point_id='sk:art-1:p-1',
                 summary='Пять дней на возврат',distance=0.1)])

    def test_all_codes(self):
        self.assertEqual(len(scope(None)),10)
        for code in SOURCES:
            for number in ('20^1','12.5','13'):
                result = self.c.call('find_articles',dict(query=number,sources=[code]))
                self.assertEqual(result['articles'][0]['id'],code+':art-'+number)
        self.assertEqual(len(self.c.lexical('Срок',None)),10)

    def test_card(self):
        self.assertIn('Пять дней',self.c.read('sk:art-1')[0]['original'])
        self.c.index.texts.return_value={'sk:art-1':dict(text='точная запись',path=[])}
        self.assertEqual(self.c.read('sk:art-1')[0]['original'],'точная запись')

    def test_separate(self):
        data=self.c.call('concepts',dict(source_id='sk',query='договор'))
        self.assertEqual(data[0]['article_ids'],['sk:art-2'])
        self.c.index.summaries.assert_not_called()
        self.ai.json.assert_not_called()

    def test_chat(self):
        def response(task, data):
            if task==PICK:
                self.assertIn('Пять дней на возврат',str(data['menu']))
                self.assertIn('sk:art-2',str(data['menu']))
                return dict(numbers=[1])
            if task==ANSWER:
                self.assertIn('Пять дней',str(data['fragments']))
                return dict(claims=[dict(text='5 дней',sources=[1])])
            return dict(terms=['Срок'])
        self.ai.json.side_effect=response
        result=investigate(self.store,self.ai,'Какой срок?',external=self.c,code='sk')
        self.assertEqual(result['status'],'draft')
        self.assertEqual(self.c.index.summaries.call_count,2)
        self.assertEqual(self.c.index.concepts.call_count,2)

    def test_csv_optional(self):
        self.ai.json.return_value=dict(summary='Срок возврата',concepts=['Договор','договор'])
        for kind,rows in Extract(self.ai,self.c).generate('sk:art-1').items():
            restored=Csv.load(kind,Csv.dump(kind,rows))
            self.assertEqual(prepare(kind,rows),prepare(kind,restored))
            self.assertEqual(len(prepare(kind,rows)),1)

    def test_guard(self):
        with self.assertRaises(ValueError):
            Service(self.store,self.ai,self.c).handle('/import',{})
        with self.assertRaises(ValueError):
            self.c.call('__init__',{})
        with self.assertRaises(ValueError):
            scope('not-a-code')

    def test_config(self):
        cfg=convert(dict(llm4=dict(model='local',base_url='http://localhost/v1'),
                  memory=dict(neo4j_uri='',gk_database='graph',neo4j_user='',neo4j_password='',embedding_db_url='')))
        self.assertEqual(cfg['corpus']['database'],'graph')
        self.assertFalse(cfg['corpus']['allow_import'])
