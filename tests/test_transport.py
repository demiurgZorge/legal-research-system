import unittest
from unittest.mock import patch
from urllib.error import URLError, HTTPError
from legal.adapters import LocalAI, ServiceError
from legal.core import PICK, Archive, investigate
from legal.service import Service


class TransportTests(unittest.TestCase):
    def setUp(self):
        self.ai = LocalAI(dict(model='local',embedding_model='model',
            embedding_url='http://user:PRIVATE@localhost:8001/embed?key=PRIVATE',
            chat_url='http://localhost:1234/v1/chat/completions'))

    @patch('urllib.request.urlopen')
    def test_chat_ok_then_embedding_refused(self, request):
        from io import BytesIO
        request.side_effect = [BytesIO(b'{"choices":[{"message":{"content":"{}"}}]}'),
                               URLError(ConnectionRefusedError())]
        store = Archive(':memory:')
        self.addCleanup(store.db.close)
        with self.assertRaisesRegex(ServiceError,'Эмбеддинги.*8001/embed.*отклонено') as ctx:
            investigate(store,self.ai,'ставка рефинансирования')
        self.assertNotIn('PRIVATE', str(ctx.exception))
        self.assertEqual(request.call_count,2)

    @patch('urllib.request.urlopen',side_effect=HTTPError('url',404,'',{},None))
    def test_chat_stage(self, request):
        with self.assertRaisesRegex(ServiceError,'LM Studio.*отбор статей.*404'):
            self.ai.json(PICK,{})

    @patch('urllib.request.urlopen',side_effect=URLError(TimeoutError()))
    def test_probe_timeout(self, request):
        with self.assertRaisesRegex(ServiceError,'истекло время'):
            Service(None,self.ai,None).handle('/check-embedding',{})
