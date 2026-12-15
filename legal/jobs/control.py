"""Прогресс и атомарная граница отмены перед сохранением."""

import json

from ..values import encode
from .context import Cancelled
from .limits import DEFAULTS


class Control:
    def __init__(self, db, job):
        self.db, self.id = db, job["id"]
        self.limits = {**DEFAULTS, **json.loads(job["limits"])}
        self.progress = {}

    def check(self, stage, details):
        if stage:
            self.progress.update(details)
            with self.db:
                if not self.db.execute(
                    "UPDATE jobs SET stage=?,progress=? WHERE id=? AND status='running'",
                    (stage, encode(self.progress), self.id),
                ).rowcount:
                    raise Cancelled()
        elif (
            self.db.execute("SELECT status FROM jobs WHERE id=?", (self.id,)).fetchone()[0]
            == "stopping"
        ):
            raise Cancelled()

    def commit(self):
        with self.db:
            if not self.db.execute(
                "UPDATE jobs SET status='saving' WHERE id=? AND status='running'", (self.id,)
            ).rowcount:
                raise Cancelled()
