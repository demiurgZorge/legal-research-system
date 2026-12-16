import json

from ..context.monitor import install as install_monitor
from ..values import digest, encode, now

KINDS = {
    "practice/analyze": "Разбор судебной практики",
    "lab": "Сравнение поиска",
    "ask": "Диалог",
    "case/study": "Исследование документа",
    "case/brief": "Обзор дела",
    "extract": "Создание CSV",
    "study": "Исследование текста",
}
ACTIVE = "('queued','running','stopping','saving')"


def install(db):
    from ..generation.queue import install as install_generation
    from ..lab.api import install as install_lab

    install_generation(db)
    install_lab(db)
    install_monitor(db)
    db.executescript(f"""
    CREATE TABLE IF NOT EXISTS workspace_settings(id INTEGER PRIMARY KEY,value TEXT);
    CREATE TABLE IF NOT EXISTS workspace_cases(dialog TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS jobs(
      id INTEGER PRIMARY KEY, dialog TEXT NOT NULL,kind TEXT NOT NULL,title TEXT,
      signature TEXT,token TEXT UNIQUE, input TEXT,limits TEXT,created TEXT,
      status TEXT,stage TEXT,progress TEXT NOT NULL DEFAULT '{{}}',error TEXT,result TEXT);
    CREATE TRIGGER IF NOT EXISTS clear_practice_input AFTER UPDATE OF status ON jobs
    WHEN NEW.kind='practice/analyze' AND NEW.status IN ('done','failed','cancelled')
    BEGIN UPDATE jobs SET input='{{}}' WHERE id=NEW.id; END;
    CREATE UNIQUE INDEX IF NOT EXISTS jobs_active ON jobs(signature) WHERE status IN {ACTIVE};
    CREATE INDEX IF NOT EXISTS jobs_status ON jobs(status,id);
    CREATE INDEX IF NOT EXISTS runs_dialog ON runs(dialog,id);
    """)


class Jobs:
    def __init__(self, db):
        self.db = db

    def recover(self):
        from ..generation.queue import recover

        recover(self.db)
        with self.db:
            self.db.execute("""UPDATE jobs SET status='failed',error='Сервер остановлен во время выполнения. Проверьте историю перед повтором.'
            WHERE status IN ('running','stopping','saving')""")

    def submit(self, kind, data, limits, token):
        if (
            kind not in KINDS
            or not isinstance(data, dict)
            or not isinstance(token, str)
            or not 1 <= len(token) <= 100
        ):
            raise ValueError("Проверьте тип и идентификатор задачи")
        case = data.get("dialog")
        if not isinstance(case, str) or not case.strip():
            raise ValueError("Укажите дело")
        target = None
        title = KINDS[kind]
        if kind == "practice/analyze":
            title = "Практика · " + str(data.get("name", ""))
            target = digest(data.get("content"))
        elif kind == "ask":
            title = data.get("question", "").strip()
            if not title:
                raise ValueError("Введите вопрос")
        elif kind == "lab":
            items = data["questions"]
            title = f"Сравнение · {len(items)} вопр." if len(items) > 1 else "Сравнение · " + items[0]["query"]
        elif kind == "case/study":
            doc = data.get("document_id")
            row = self.db.execute(
                "SELECT name FROM case_files WHERE dialog=? AND id=? AND active=1", (case, doc)
            ).fetchone()
            if not row:
                raise ValueError("Документ отсутствует в деле")
            title = row[0]
            target = str(doc)
        elif kind in ("extract", "study"):
            title = data.get("node_id") or data.get("point") or title
            target = title
        signature = digest([None if kind == "practice/analyze" else case, kind, target])
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            row = self.db.execute(
                f"SELECT id FROM jobs WHERE token=? OR (signature=? AND status IN {ACTIVE}) ORDER BY token=? DESC LIMIT 1",
                (token, signature, token),
            ).fetchone()
            if row:
                return dict(id=row[0], duplicate=True)
            job = self.db.execute(
                """INSERT INTO jobs(dialog,kind,title,signature,token,input,limits,created,status)
            VALUES(?,?,?,?,?,?,?,?,'queued')""",
                (case, kind, title[:160], signature, token, encode(data), encode(limits), now()),
            )
            return dict(id=job.lastrowid, duplicate=False)

    def claim(self):
        with self.db:
            row = self.db.execute(
                "SELECT * FROM jobs WHERE status='queued' ORDER BY CASE kind WHEN 'ask' THEN 0 WHEN 'case/study' THEN 1 WHEN 'case/brief' THEN 1 ELSE 2 END,id LIMIT 1"
            ).fetchone()
            if (
                row
                and self.db.execute(
                    "UPDATE jobs SET status='running' WHERE id=? AND status='queued'", (row["id"],)
                ).rowcount
            ):
                return dict(row)

    def cancel(self, job):
        with self.db:
            self.db.execute(
                """UPDATE jobs SET status=CASE status WHEN 'queued' THEN 'cancelled' ELSE 'stopping' END
            WHERE id=? AND status IN ('queued','running')""",
                (job,),
            )
        return dict(id=job)

    def finish(self, job, status, result=None, error=None):
        with self.db:
            self.db.execute(
                """UPDATE jobs SET status=CASE WHEN status='stopping' THEN 'cancelled' ELSE ? END,
             result=?,error=? WHERE id=?""",
                (status, encode(result), error, job),
            )

    def listing(self):
        rows = self.db.execute(f"""SELECT id,dialog,kind,title,created,status,stage,progress,error,
        json_extract(input,'$.document_id') AS document_id,json_extract(limits,'$.rounds') AS rounds,json_extract(result,'$.stop') AS stop
        FROM jobs WHERE status IN {ACTIVE} OR id IN (SELECT id FROM jobs ORDER BY id DESC LIMIT 25)
        ORDER BY CASE status WHEN 'running' THEN 0 WHEN 'saving' THEN 0 WHEN 'stopping' THEN 0 WHEN 'queued' THEN 1 ELSE 2 END,
        CASE WHEN status='queued' THEN id ELSE -id END""")
        return [dict(dict(r), progress=json.loads(r["progress"])) for r in rows]

    def result(self, job):
        row = self.db.execute(
            "SELECT result FROM jobs WHERE id=? AND status='done'", (job,)
        ).fetchone()
        if not row:
            raise ValueError("Результат пока недоступен")
        return json.loads(row[0])

    def cases(self):
        return [
            r[0]
            for r in self.db.execute("""SELECT dialog FROM workspace_cases
        UNION SELECT dialog FROM runs UNION SELECT dialog FROM case_files
        UNION SELECT dialog FROM jobs ORDER BY dialog""")
        ]
