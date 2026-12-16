"""Журнал запросов. Карточки запрашиваются отдельно от содержимого."""

import json
from contextlib import contextmanager
from contextvars import ContextVar
from time import perf_counter

from ..jobs.context import current_job, limit
from ..values import encode

_usage = ContextVar("usage", default=None)


def record_usage(result):
    target = _usage.get()
    if target is not None and isinstance(result, dict):
        usage = result.get("usage") or {}
        for key in ("prompt_tokens", "completion_tokens"):
            if isinstance(usage.get(key), int):
                target[key] = usage[key]


def install(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS context_steps(
        id INTEGER PRIMARY KEY,job INTEGER NOT NULL, summary TEXT NOT NULL, body TEXT NOT NULL);
    CREATE INDEX IF NOT EXISTS context_job ON context_steps(job,id);
    """)


def read(db, data):
    case = data["dialog"]
    tasks = [
        dict(r)
        for r in db.execute(
            "SELECT id,title,status,kind FROM jobs WHERE dialog=? ORDER BY id DESC LIMIT 100",
            (case,),
        )
    ]
    job = data.get("job") or (tasks[0]["id"] if tasks else None)
    if "step" in data:
        r = db.execute(
            """SELECT c.body FROM context_steps c JOIN jobs j ON j.id=c.job
            WHERE j.dialog=? AND c.job=? AND c.id=?""",
            (case, job, data["step"]),
        ).fetchone()
        if not r:
            raise ValueError("Шаг не найден в этом деле")
        return json.loads(r[0])
    rows = db.execute(
        """SELECT c.id,c.summary FROM context_steps c JOIN jobs j ON j.id=c.job
        WHERE j.dialog=? AND c.job=? ORDER BY c.id""",
        (case, job),
    )
    return dict(tasks=tasks, job=job, steps=[dict(id=r[0], **json.loads(r[1])) for r in rows])


@contextmanager
def monitor(stage, summary, body):
    job = current_job()
    if not job:
        yield
        return
    usage = {}
    token = _usage.set(usage)
    start = perf_counter()
    meta = dict(
        label=stage,
        status="running",
        window=limit("window"),
        reserve=limit("reserve"),
        margin=limit("margin"),
        **summary,
    )
    try:
        with job.db:
            key = job.db.execute(
                "INSERT INTO context_steps(job,summary,body) VALUES(?,?,?)",
                (job.id, encode(meta), encode(body)),
            ).lastrowid
        try:
            yield usage
            meta["status"] = "done"
        except Exception:
            meta["status"] = "failed"
            raise
        finally:
            meta.update(usage, ms=round((perf_counter() - start) * 1000))
            with job.db:
                job.db.execute("UPDATE context_steps SET summary=? WHERE id=?", (encode(meta), key))
    finally:
        _usage.reset(token)


def local_step(label, params, result):
    with monitor(
        label, dict(local=True, estimate=0, parts={}, cuts=[]), dict(input=params, result=result)
    ):
        pass
