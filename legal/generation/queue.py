import json

from ..values import encode, now
from .methods import METHODS
from .prompts import TEMPLATE, Prompts


def install(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS gen_prompts(id INTEGER PRIMARY KEY,kind TEXT,system TEXT,template TEXT,note TEXT,created TEXT);
    CREATE TABLE IF NOT EXISTS gen_jobs(id INTEGER PRIMARY KEY,code TEXT,created TEXT,status TEXT,config TEXT,token TEXT);
    CREATE UNIQUE INDEX IF NOT EXISTS gen_active ON gen_jobs(code) WHERE status IN ('queued','paused');
    CREATE TABLE IF NOT EXISTS gen_items(id INTEGER PRIMARY KEY,job INTEGER,unit TEXT,status TEXT DEFAULT 'pending',
      result TEXT,error TEXT,seconds REAL,attempt INTEGER DEFAULT 0);
    CREATE INDEX IF NOT EXISTS gen_pending ON gen_items(job,id) WHERE status='pending';
    CREATE INDEX IF NOT EXISTS gen_progress ON gen_items(job,status,id);
    """)
    for kind, method in METHODS.items():
        if not db.execute("SELECT 1 FROM gen_prompts WHERE kind=?", (kind,)).fetchone():
            Prompts(db).save(
                dict(
                    kind=kind, system=method.instruction, template=TEMPLATE, note="Исходная версия"
                )
            )


def recover(db):
    with db:
        db.execute("UPDATE gen_items SET status='pending' WHERE status='running'")
        db.execute("UPDATE gen_jobs SET status='paused' WHERE status='queued'")


class Queue:
    def __init__(self, db):
        self.db = db

    def active(self, code):
        return self.db.execute(
            """SELECT 1 FROM gen_jobs j WHERE code=? AND
          (status IN ('queued','paused') OR EXISTS(SELECT 1 FROM gen_items i WHERE i.job=j.id AND i.status='running'))""",
            (code,),
        ).fetchone()

    def start(self, config, items, token):
        code = config["options"]["code"]
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            if self.active(code):
                raise ValueError("По кодексу уже есть активная обработка")
            job = self.db.execute(
                "INSERT INTO gen_jobs(code,created,status,config,token) VALUES(?,?,'queued',?,?)",
                (code, now(), encode(config), token),
            ).lastrowid
            self.db.executemany(
                "INSERT INTO gen_items(job,unit) VALUES(?,?)", ((job, encode(i)) for i in items)
            )
        return dict(id=job)

    def control(self, job, action):
        with self.db:
            self.db.execute("BEGIN IMMEDIATE")
            r = self.db.execute("SELECT * FROM gen_jobs WHERE id=?", (job,)).fetchone()
            if not r:
                raise ValueError("Нет такого процесса")
            transitions = {
                ("queued", "pause"): "paused",
                ("paused", "resume"): "queued",
                ("queued", "stop"): "stopped",
                ("paused", "stop"): "stopped",
                ("done", "retry"): "queued",
            }
            status = transitions.get((r["status"], action))
            if not status:
                raise ValueError("Состояние задания изменилось")
            if action == "retry":
                if (
                    self.active(r["code"])
                    or self.db.execute(
                        "SELECT max(id) FROM gen_jobs WHERE code=?", (r["code"],)
                    ).fetchone()[0]
                    != job
                ):
                    raise ValueError("Есть более новый запуск. Пересчитайте план.")
                if not self.db.execute(
                    "UPDATE gen_items SET status='pending',error=NULL WHERE job=? AND status='error'",
                    (job,),
                ).rowcount:
                    raise ValueError("Нет ошибок для повтора")
            self.db.execute("UPDATE gen_jobs SET status=? WHERE id=?", (status, job))
        return dict(status=status)

    def claim(self):
        with self.db:
            if not self.db.execute(
                "SELECT 1 FROM gen_jobs WHERE status='queued' LIMIT 1"
            ).fetchone():
                return None
            row = self.db.execute("""SELECT i.id,i.job,i.unit,j.config FROM gen_items i JOIN gen_jobs j ON j.id=i.job
              WHERE j.status='queued' AND i.status='pending' ORDER BY j.id,i.id LIMIT 1""").fetchone()
            if (
                row
                and self.db.execute(
                    """UPDATE gen_items SET status='running',attempt=attempt+1
              WHERE id=? AND status='pending' AND job IN (SELECT id FROM gen_jobs WHERE status='queued')""",
                    (row["id"],),
                ).rowcount
            ):
                return dict(row)

    def finish(self, row, seconds, result=None, error=None):
        with self.db:
            self.db.execute(
                "UPDATE gen_items SET status=?,seconds=?,result=?,error=? WHERE id=?",
                ("error" if error else "done", seconds, encode(result), error, row["id"]),
            )
            self.db.execute(
                """UPDATE gen_jobs SET status='done' WHERE id=? AND status IN ('queued','paused')
                AND NOT EXISTS(SELECT 1 FROM gen_items WHERE job=? AND status IN ('pending','running'))""",
                (row["job"], row["job"]),
            )

    def listing(self):
        return [
            dict(r)
            for r in self.db.execute("""SELECT j.id,j.status,j.code,j.created,
          json_extract(j.config,'$.options.kind') AS kind,count(*) AS total,
          sum(i.status='done') AS done,sum(i.status='error') AS errors,
          sum(i.status='pending') AS pending,sum(i.seconds) AS elapsed,
          sum(json_array_length(i.result,'$.values')) AS outputs,
          sum(json_extract(i.result,'$.reused')) AS reused,
          max(CASE WHEN i.status='running' THEN json_extract(i.unit,'$.node')||' · '||json_extract(i.unit,'$.title') END) AS current
          FROM gen_jobs j JOIN gen_items i ON i.job=j.id GROUP BY j.id ORDER BY j.id DESC""")
        ]

    def log(self, job, offset, errors):
        rows = self.db.execute(
            """SELECT id,status,unit,seconds,result,error,attempt FROM gen_items
        WHERE job=? AND (status='error' OR (status='done' AND ?=0)) ORDER BY id DESC LIMIT 21 OFFSET ?""",
            (job, int(errors), max(0, offset)),
        ).fetchall()
        config = self.db.execute("SELECT config FROM gen_jobs WHERE id=?", (job,)).fetchone()
        if not config:
            raise ValueError("Задание не найдено")
        return dict(
            config=json.loads(config[0]),
            more=len(rows) > 20,
            items=[
                dict(dict(r), unit=json.loads(r["unit"]), result=json.loads(r["result"]))
                for r in rows[:20]
            ],
        )
