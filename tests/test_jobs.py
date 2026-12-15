import json
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Event
from unittest.mock import Mock
from uuid import uuid4

from legal.jobs.api import Workspace
from legal.jobs.context import running
from legal.jobs.control import Control
from legal.jobs.limits import Settings
from legal.jobs.repository import Jobs, install
from legal.jobs.worker import Worker
from legal.retrieval.ranking import rank
from legal.storage.archive import Archive


class JobTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.store = Archive(Path(folder.name) / "jobs.sqlite")
        self.addCleanup(self.store.db.close)
        self.db = self.store.db
        install(self.db)
        self.ai = Mock(model="test", space="test", max_rounds=9)
        self.ai.json.return_value = {}
        self.ai.vector.return_value = [1, 0]
        self.ai.decide.return_value = dict(content="готово")
        self.api = Workspace(self.store, self.ai, None, False)
        self.jobs = self.api.jobs
        self.settings = self.api.settings
        self.worker = Worker(self.store, self.ai, None)

    def submit(self, case="А", token=None):
        return self.jobs.submit(
            "ask",
            dict(dialog=case, question="Проверка"),
            self.settings.values(),
            token or str(uuid4()),
        )

    def test_two_tabs(self):
        def send(i):
            store = self.store.fork()
            with closing(store.db):
                return Jobs(store.db).submit(
                    "ask",
                    dict(dialog="А", question=str(i)),
                    Settings(store.db, self.ai).values(),
                    str(i),
                )

        with ThreadPoolExecutor(4) as pool:
            result = list(pool.map(send, range(8)))
        self.assertEqual(len({r["id"] for r in result}), 1)
        self.assertEqual(sum(not r["duplicate"] for r in result), 1)

    def test_saved_limits_and_recovery(self):
        defaults = self.settings.values()
        self.assertEqual(defaults["rounds"], 9)
        for invalid in [
            dict(rounds=51),
            dict(reading=10, candidates=8),
            dict(history=-1),
            dict(calls=True),
        ]:
            with self.assertRaises(ValueError):
                self.settings.save(dict(defaults, **invalid))
        self.submit(token="once")
        self.settings.save(dict(defaults, rounds=2))
        self.submit("Б")
        self.assertEqual(json.loads(self.jobs.claim()["limits"])["rounds"], 9)
        self.jobs.recover()
        self.assertEqual(json.loads(self.jobs.claim()["limits"])["rounds"], 2)
        self.assertTrue(self.submit(token="once")["duplicate"])
        self.assertIn("failed", [j["status"] for j in self.jobs.listing()])

    def test_cancel_and_read_while_busy(self):
        entered, release = Event(), Event()

        def slow(*args):
            entered.set()
            release.wait(5)
            return {}

        self.ai.json.side_effect = slow
        active = self.submit()
        self.worker.thread.start()
        try:
            self.assertTrue(entered.wait(4))
            other = self.submit("Б")
            self.assertFalse(other["duplicate"])
            self.assertTrue(self.submit()["duplicate"])
            self.assertEqual(self.api.handle("/case/list", dict(dialog="А"))["files"], [])
            self.jobs.cancel(other["id"])
            self.jobs.cancel(active["id"])
            self.assertEqual({j["status"] for j in self.jobs.listing()}, {"cancelled", "stopping"})
        finally:
            self.worker.stop.set()
            release.set()
            self.worker.thread.join(5)
        self.assertEqual({j["status"] for j in self.jobs.listing()}, {"cancelled"})
        self.assertFalse(self.store.history("А"))
        self.ai.vector.assert_not_called()

    def test_budget_applied_by_graph(self):
        self.settings.save(
            dict(self.settings.values(), rounds=1, calls=1, candidates=1, reading=1, history=0)
        )
        self.store.record("А", dict(question="Старый", claims=[]))
        self.submit()
        job = self.jobs.claim()
        with running(Control(self.db, job)):
            hits = [dict(article=k, point=k, kind="title", score=1) for k in "abc"]
            self.assertEqual(len(rank([hits])), 1)
        self.ai.decide.return_value = dict(
            content="",
            tool_calls=[
                dict(
                    id=k,
                    function=dict(
                        name="get_text", arguments=json.dumps(dict(node_id="gk:art-" + k))
                    ),
                )
                for k in "12"
            ],
        )
        self.worker.perform(self.store, self.jobs, job)
        self.assertEqual(self.jobs.listing()[0]["status"], "done")
        report = self.store.history("А")[-1]
        self.assertEqual(report["stop"], "limit")
        self.assertEqual(report["steps"], 1)
        self.assertFalse(self.ai.json.call_args_list[0].args[1]["history"])
        self.assertEqual(report["trace"][-2]["events"][1]["status"], "batch_limit")
        self.assertTrue(self.submit("А")["id"] > job["id"])
        with self.assertRaises(ValueError):
            self.api.handle("/report", dict(id=report["id"], dialog="Б"))
