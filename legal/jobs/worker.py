import json
import logging
from contextlib import closing
from threading import Event, Thread

from ..adapters import ServiceError
from ..service import Service
from .context import Cancelled, checkpoint, committing, running
from .control import Control
from .repository import KINDS, Jobs


class Worker:
    def __init__(self, archive, ai, corpus, writable=False):
        self.writable = writable
        self.archive, self.ai, self.corpus = archive, ai, corpus
        self.stop = Event()
        self.thread = Thread(target=self.run, daemon=True, name="research-worker")

    def run(self):
        store = self.archive.fork()
        with closing(store.db):
            jobs = Jobs(store.db)
            while not self.stop.is_set():
                job = jobs.claim()
                if not job:
                    if self.writable and self.corpus:
                        from ..generation.runner import step

                        if step(store.db, self.corpus, self.ai):
                            continue
                    self.stop.wait(0.25)
                    continue
                self.perform(store, jobs, job)

    def perform(self, store, jobs, job):
        control = Control(store.db, job)
        try:
            with running(control):
                kind = job["kind"]
                checkpoint(KINDS[kind])
                service = Service(store, self.ai, self.corpus)
                if kind == "practice/analyze":
                    from ..practice.extraction import analyze

                    result = analyze(self.ai, json.loads(job["input"]))
                    committing()
                elif kind == "lab":
                    from ..lab.experiments import experiment

                    result = experiment(self.corpus, self.ai, json.loads(job["input"]))
                else:
                    result = service.handle("/" + kind, json.loads(job["input"]))
                if kind == "ask":
                    result = dict(id=result["id"], stop=result["stop"], steps=result["steps"])
                elif kind.startswith("case/"):
                    result = None
                elif kind == "extract":
                    committing()
                jobs.finish(job["id"], "done", result)
        except Cancelled:
            jobs.finish(job["id"], "cancelled")
        except Exception as exc:
            logging.warning("Job %s failed (%s)", job["id"], type(exc).__name__)
            message = (
                str(exc)[:250]
                if isinstance(exc, (ValueError, ServiceError))
                else type(exc).__name__
            )
            jobs.finish(job["id"], "failed", error=message)
