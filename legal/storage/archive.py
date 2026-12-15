import json
import sqlite3

from ..agent.prompts import METHOD
from ..context.manager import ContextManager
from ..documents.repository import Documents
from ..drafts.repository import Drafts
from ..jobs.context import committing
from ..values import cosine, digest, encode, now


class Archive:
    """Неизменяемые версии исследований. Поиск только по активным версиям."""

    def __init__(self, path, initialize=True):
        self.path = path
        self.db = sqlite3.connect(path, timeout=15)
        self.db.row_factory = sqlite3.Row
        self.documents = Documents(self.db, initialize)
        self.drafts = Drafts(self.db, initialize)
        if not initialize:
            return
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS studies(
            id TEXT PRIMARY KEY, point TEXT, article TEXT, title TEXT,
            original TEXT, method TEXT, model TEXT, created TEXT);
        CREATE TABLE IF NOT EXISTS active(point TEXT PRIMARY KEY, study TEXT);
        CREATE TABLE IF NOT EXISTS artifacts(
            study TEXT, kind TEXT, description TEXT, vector TEXT,
            PRIMARY KEY(study,kind,description));
        CREATE TABLE IF NOT EXISTS runs(
            id INTEGER PRIMARY KEY, created TEXT, dialog TEXT, report TEXT);
        """)

    def fork(self):
        return Archive(self.path, initialize=False)

    def record(self, dialog, report, files=()):
        committing()
        with self.db:
            run_id = self.db.execute(
                "INSERT INTO runs(created,dialog,report) VALUES(?,?,?)",
                (now(), dialog, encode(report)),
            ).lastrowid
            self.drafts.save(run_id, files)
            return run_id

    def history(self, dialog, limit=10):
        rows = self.db.execute(
            "SELECT id,created,report FROM runs WHERE dialog=? ORDER BY id DESC LIMIT ?",
            (dialog, limit),
        )
        return [dict(id=r["id"], created=r["created"], **json.loads(r["report"])) for r in rows][
            ::-1
        ]

    def study(self, item, ai):
        point, article, title, original = [
            item[k].strip() for k in ("point", "article", "title", "text")
        ]
        if not original or not article or not (point == article or point.startswith(article + ":")):
            raise ValueError("Проверьте текст, article и point")
        key = digest([point, article, title, original, METHOD, ai.model, ai.space])
        cached = self.db.execute("SELECT 1 FROM studies WHERE id=?", (key,)).fetchone()
        if not cached:
            result, _ = ContextManager(ai).json(
                "Исследование текста", METHOD, dict(title=title, text=original)
            )
            summary, concepts = result["summary"], result["concepts"]
            if (
                not isinstance(summary, str)
                or not summary.strip()
                or not isinstance(concepts, list)
            ):
                raise ValueError("Неверная структура результата исследования")
            values = [("summary", summary.strip())]
            values.extend(
                ("concept", c)
                for c in dict.fromkeys(
                    x.strip() for x in concepts if isinstance(x, str) and x.strip()
                )
            )
            vectors = [ai.vector(text) for _, text in values]
            for v in vectors:
                cosine(vectors[0], v)
        committing()
        with self.db:
            if not cached:
                self.db.execute(
                    "INSERT OR IGNORE INTO studies VALUES(?,?,?,?,?,?,?,?)",
                    (
                        key,
                        point,
                        article,
                        title,
                        original,
                        METHOD + " / " + ai.model,
                        ai.space,
                        now(),
                    ),
                )
                self.db.executemany(
                    "INSERT OR IGNORE INTO artifacts VALUES(?,?,?,?)",
                    [(key, kind, text, encode(v)) for (kind, text), v in zip(values, vectors)],
                )
            self.db.execute("INSERT OR REPLACE INTO active VALUES(?,?)", (point, key))
        return key

    def retrieve(self, query, space):
        rows = self.db.execute(
            """
        SELECT s.id,s.article,s.title,s.point,a.kind,a.description,a.vector,b.description summary
        FROM active x JOIN studies s ON x.study=s.id JOIN artifacts a ON a.study=s.id
        JOIN artifacts b ON b.study=s.id AND b.kind='summary' WHERE s.model=?""",
            (space,),
        )
        hits = []
        for row in rows:
            hit = dict(row)
            hit["score"] = cosine(query, json.loads(hit.pop("vector")))
            hits.append(hit)
        return hits

    def read(self, article):
        rows = self.db.execute(
            """SELECT s.id,s.point,s.title,s.original FROM active x
            JOIN studies s ON x.study=s.id WHERE s.article=? ORDER BY x.rowid""",
            (article,),
        )
        return [dict(r) for r in rows]

    def read_point(self, point):
        rows = self.db.execute(
            """SELECT s.id,s.article,s.point,s.title,s.original
            FROM active x JOIN studies s ON x.study=s.id WHERE x.point=?""",
            (point,),
        )
        return [dict(r) for r in rows]
