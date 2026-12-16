import json

from ..agent.activity import for_browser
from ..service import Service
from ..lab.api import Lab
from .limits import Settings
from .repository import Jobs


class Workspace:
    def __init__(self, store, ai, corpus, writable):
        self.store, self.ai, self.corpus, self.writable = store, ai, corpus, writable
        self.jobs = Jobs(store.db)
        self.settings = Settings(store.db, ai)

    def handle(self, path, data):
        if path.startswith("/generation/"):
            from ..generation.api import GenerationAPI

            return GenerationAPI(self.store, self.corpus, self.ai, self.writable).handle(path, data)
        if path.startswith("/lab/"):
            return Lab(self.store.db, self.corpus).handle(path, data)
        if path == "/context":
            from ..context.monitor import read

            return read(self.store.db, data)
        if path == "/settings":
            return self.settings.save(data["values"]) if "values" in data else self.settings.panel()
        if path == "/jobs":
            return dict(jobs=self.jobs.listing(), cases=self.jobs.cases())
        if path == "/jobs/start":
            payload = data["input"]
            if data["kind"] == "lab":
                payload = Lab(self.store.db, self.corpus).snapshot(payload)
            return self.jobs.submit(data["kind"], payload, self.settings.values(), data["token"])
        if path == "/jobs/cancel":
            return self.jobs.cancel(data["id"])
        if path == "/jobs/result":
            return self.jobs.result(data["id"])
        if path == "/cases/new":
            case = data["dialog"].strip()
            if not case:
                raise ValueError("Укажите имя дела")
            with self.store.db:
                self.store.db.execute("INSERT OR IGNORE INTO workspace_cases VALUES(?)", (case,))
            return dict(dialog=case)
        if path == "/links":
            case = data["dialog"]
            history = self.store.db.execute(
                "SELECT id,substr(json_extract(report,'$.question'),1,80) AS question FROM runs WHERE dialog=? ORDER BY id DESC LIMIT 20",
                (case,),
            )
            files = self.store.db.execute(
                "SELECT id,name FROM case_files WHERE dialog=? AND active=1 ORDER BY id", (case,)
            )
            return dict(
                history=list(map(dict, history)),
                files=list(map(dict, files)),
                drafts=self.store.drafts.list(case),
            )
        if path == "/report":
            row = self.store.db.execute(
                "SELECT id,created,report FROM runs WHERE id=? AND dialog=?",
                (data["id"], data["dialog"]),
            ).fetchone()
            if not row:
                raise ValueError("Ответ отсутствует в деле")
            return for_browser(dict(id=row[0], created=row[1], **json.loads(row[2])))
        return Service(self.store, self.ai, self.corpus, self.writable).handle(path, data)
