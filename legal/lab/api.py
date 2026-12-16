import json

from ..sources import get_source
from ..values import encode
from .catalog import Catalog
from .inventory import inventory
from .settings import DEFAULTS, FIELDS, article_id, question, validate


def install(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS lab_questions(id INTEGER PRIMARY KEY,body TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS lab_settings(id INTEGER PRIMARY KEY,body TEXT NOT NULL);
    """)


class Lab:
    def __init__(self, db, corpus):
        self.db = db
        self.corpus = corpus

    def questions(self):
        return [
            dict(id=r[0], **json.loads(r[1]))
            for r in self.db.execute("SELECT id,body FROM lab_questions ORDER BY id")
        ]

    def settings(self):
        row = self.db.execute("SELECT body FROM lab_settings WHERE id=1").fetchone()
        return {**DEFAULTS, **json.loads(row[0])} if row else DEFAULTS.copy()

    def snapshot(self, data):
        if not self.corpus:
            raise ValueError("Подключите корпус кодексов")
        if data.get("batch") is True:
            items = self.questions()
            if not items:
                raise ValueError("Добавьте контрольный вопрос")
        else:
            items = [question(data, False)]
        return dict(dialog=data.get("dialog"), questions=items, settings=self.settings())

    def handle(self, path, data):
        if path == "/lab/state":
            runs = [
                dict(row)
                for row in self.db.execute("""SELECT id,title,created,status,dialog,error
               FROM jobs WHERE kind='lab' ORDER BY id DESC""")
            ]
            return dict(
                questions=self.questions(), fields=FIELDS, settings=self.settings(), runs=runs
            )
        if path == "/lab/settings":
            settings = validate(data["settings"])
            with self.db:
                self.db.execute(
                    "INSERT OR REPLACE INTO lab_settings VALUES(1,?)", (encode(settings),)
                )
            return settings
        if path == "/lab/question":
            body = encode(question(data))
            with self.db:
                if data.get("id"):
                    if not self.db.execute(
                        "UPDATE lab_questions SET body=? WHERE id=?", (body, data["id"])
                    ).rowcount:
                        raise ValueError("Вопрос отсутствует")
                else:
                    self.db.execute("INSERT INTO lab_questions(body) VALUES(?)", (body,))
            return self.questions()
        if not self.corpus:
            raise ValueError("Включите corpus.enabled и перезапустите сервер")
        if path == "/lab/inventory":
            return inventory(self.corpus, get_source(data["code"]).id)
        if path == "/lab/article":
            return Catalog(self.corpus).article(article_id(data["article"]))
        if path in ("/lab/concept", "/lab/summary"):
            return Catalog(self.corpus).inspect(path.split("/")[-1], str(data["id"]))
        raise ValueError("Неизвестная операция лаборатории")
