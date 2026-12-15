import unittest
from legal.core import Archive, investigate, numbers, cosine, rank, METHOD, PICK, ANSWER


class Model:
    model = 'fake'
    space = 'unit'
    vectors = 0
    def decide(self, messages, tools):
        return {"content":"Проверено"}

    def vector(self, value):
        self.vectors += 1
        return [1,0] if 'срок' in value else [0,1]

    def json(self, task, data):
        if task == METHOD:
            return dict(summary=data['text'], concepts=['срок','срок'])
        if task == PICK:
            self.menu = data['menu']
            return dict(numbers=[1,1,0,500])
        if task == ANSWER:
            return dict(claims=[dict(text='A',sources=[1]),dict(text='B',sources=[999])])
        return dict(terms=['срок'])


class Research(unittest.TestCase):
    def setUp(self):
        self.db = Archive(':memory:')
        self.addCleanup(self.db.db.close)
        self.ai = Model()
        self.row = dict(point='demo:art-1:p-1',article='demo:art-1',title='Правило',text='срок 5 дней')

    def test_reuse(self):
        key = self.db.study(self.row,self.ai)
        self.assertEqual(key,self.db.study(self.row,self.ai))
        self.assertEqual(self.ai.vectors,2)
        self.assertEqual(len(self.db.retrieve([1,0],'unit')),2)
        self.assertEqual(self.db.retrieve([1,0],'other'),[])

    def test_version(self):
        self.db.study(self.row,self.ai)
        investigate(self.db,self.ai,'срок')
        self.db.study(dict(self.row,text='срок 9 дней'),self.ai)
        self.assertEqual(self.db.read('demo:art-1')[0]['original'],'срок 9 дней')
        self.assertEqual(self.db.history('default')[0]['evidence'][0]['original'],'срок 5 дней')

    def test_overview(self):
        for i in range(56):
            self.db.study(dict(self.row,point=str(i),article=str(i)),self.ai)
        out = investigate(self.db,self.ai,'вопрос','one')
        self.assertEqual(len(self.ai.menu),40)
        self.assertEqual(len(out['selected']),1)
        self.assertEqual(out['claims'],[dict(text='A',sources=[1])])
        self.assertEqual(self.db.history('two'),[])
        self.assertEqual(self.db.history('one')[0]['id'],out['id'])

    def test_no_hit(self):
        self.assertEqual(investigate(self.db,self.ai,'x')['status'],'no_candidates')

    def test_missing_source(self):
        class Corpus:
            def retrieve(self,*args):
                return [dict(article='a',point='a',kind='summary',title='A',
                             score=1,summary='abc',external=True)]
            def read(self,key):
                return []
        out = investigate(self.db,self.ai,'x',external=Corpus())
        self.assertEqual(out['status'],'no_evidence')
        self.assertFalse(out['claims'])

    def test_failed_embedding_preserves_active(self):
        self.db.study(self.row,self.ai)
        self.ai.vector = lambda text: [0,0]
        with self.assertRaises(ValueError):
            self.db.study(dict(self.row,text='new'),self.ai)
        self.assertEqual(self.db.read(self.row['article'])[0]['original'],self.row['text'])

    def test_ids(self):
        self.assertEqual(numbers([True,1,'2',-1,9,1],2),[1])
        with self.assertRaises(ValueError):
            cosine([1],[1,0])

    def test_cross_channel(self):
        def hit(a,k,s):
            return dict(article=a,point=a,kind=k,score=s)
        result = rank([[hit('a','summary',1),hit('b','summary',.8),hit('b','concept',.9)]])
        self.assertEqual(result[0]['article'],'b')
