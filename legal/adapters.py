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
