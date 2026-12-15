from unittest import TestCase
from unittest.mock import Mock
from legal.corpus import ExistingCorpus
from legal.diagnostics import summarize


class DiagnosticsTests(TestCase):
    rows = [dict(code='gk',model='old',dim=1024,n=150),
            dict(code='tk',model='new',dim=1024,n=100)]

    def test_filter_counts(self):
        info = summarize(self.rows,['gk'],'new',1024)
        self.assertEqual((info['total'],info['scoped'],info['matching']),(250,150,0))
        self.assertIn('embedding_model',info['message'])

    def test_scope_and_dimension(self):
        self.assertIn('кодексов',summarize(self.rows,['nk'],'new',1024)['message'])
        self.assertIn('Размерность',summarize(self.rows,['tk'],'new',768)['message'])
        self.assertIn('пуста',summarize([],['tk'],'new',768)['message'])

    def test_explicit_override_only(self):
        ai = Mock(space='new')
        ai.vector.return_value = [1]*1024
        corpus = ExistingCorpus({'postgres':''},ai)
        corpus.index.rows = Mock(side_effect=[[dict(db='db',schema='public')],self.rows,[]])
        corpus.call('concepts',dict(query='ценные бумаги',source_id='gk',model='old'))
        self.assertEqual(corpus.index.rows.call_args.args[-2],'old')
        self.assertEqual(ai.space,'new')

    def test_mismatched_dimension_rejected(self):
        ai=Mock(space='new')
        ai.vector.return_value=[1]*768
        corpus=ExistingCorpus({'postgres':''},ai)
        corpus.index.rows=Mock(side_effect=[[dict(db='db',schema='public')],self.rows])
        with self.assertRaises(ValueError):
            corpus.call('concepts',dict(query='ценные бумаги',model='old'))
