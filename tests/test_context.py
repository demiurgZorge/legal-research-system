import unittest
from unittest.mock import Mock, patch

from legal.adapters import LocalAI
from legal.agent.nodes.conclusion import Conclusion
from legal.context.manager import ContextManager
from legal.context.memory import excerpts, notebook
from legal.context.monitor import read
from legal.jobs.context import running
from legal.jobs.control import Control
from legal.jobs.limits import Settings
from legal.jobs.repository import Jobs, install
from legal.storage.archive import Archive


class ContextTests(unittest.TestCase):
    def setUp(self):
        self.store = Archive(":memory:")
        self.addCleanup(self.store.db.close)
        self.db = self.store.db
        install(self.db)
        self.ai = LocalAI(
            dict(
                model="test",
                embedding_model="emb",
                chat_url="http://localhost",
                embedding_url="http://localhost",
            )
        )
        self.settings = Settings(self.db, self.ai)
        self.config = dict(self.settings.values(), window=4096, reserve=1024, margin=512)
        self.jobs = Jobs(self.db)
        self.jobs.submit("ask", dict(dialog="a", question="test"), self.config, "context")
        self.control = Control(self.db, self.jobs.claim())
        self.manager = ContextManager(self.ai)

    def test_actual_usage_and_scope(self):
        def response(url, payload, *args):
            self.assertEqual(payload["max_tokens"], 1024)
            info = read(self.db, dict(dialog="a"))
            self.assertEqual(info["steps"][0]["status"], "running")
            return dict(
                usage=dict(prompt_tokens=57, completion_tokens=12),
                choices=[dict(message=dict(content="{}"))],
            )

        with running(self.control), patch.object(self.ai, "post", side_effect=response):
            self.manager.json(
                "Разбор", "инструкция", dict(question="Мой вопрос", history=[["я" * 10000, []]])
            )
        info = read(self.db, dict(dialog="a"))
        step = info["steps"][0]
        self.assertEqual((step["prompt_tokens"], step["completion_tokens"]), (57, 12))
        self.assertGreater(step["before"], step["estimate"])
        body = read(self.db, dict(dialog="a", step=step["id"]))
        self.assertEqual(body["question"], "Мой вопрос")
        self.assertEqual(body["history"], [])
        self.assertFalse(read(self.db, dict(dialog="b", job=info["job"]))["steps"])
        with self.assertRaises(ValueError):
            read(self.db, dict(dialog="b", job=info["job"], step=step["id"]))

    def test_blocks_oversized_question(self):
        with running(self.control), patch.object(self.ai, "post") as post:
            with self.assertRaisesRegex(ValueError, "Контекст"):
                self.manager.json("test", "s", dict(question="я" * 12000))
            post.assert_not_called()
        self.assertEqual(read(self.db, dict(dialog="a"))["steps"][0]["status"], "failed")

    def test_no_orphan_tool_messages(self):
        turns = []
        for index in range(3):
            turns.extend(
                [
                    dict(role="assistant", tool_calls=[dict(id=str(index))]),
                    dict(role="tool", tool_call_id=str(index), content="ю" * 9000),
                ]
            )
        with running(self.control):
            req = self.manager.pack(
                "test", "s", dict(question="важно"), turns, [dict(name="quote_article")]
            )
        self.assertEqual(len(req.turns), 2)
        self.assertEqual(req.turns[0]["tool_calls"][0]["id"], req.turns[1]["tool_call_id"])
        self.assertLessEqual(req.estimate, 2560)
        self.assertEqual(len(turns[-1]["content"]), 9000)

    def test_final_sources(self):
        rows = [
            dict(article="gk:art-1", point=str(i), original="текст " * 600 + "неустойка")
            for i in range(100)
        ]
        ai = Mock()
        ai.json.return_value = dict(
            claims=[dict(sources=[100], text="не передано"), dict(sources=[1], text="верно")]
        )
        with running(self.control):
            result = Conclusion(ai)(
                dict(evidence=rows, request=dict(question="неустойка"), note="", stop="limit")
            )
        self.assertEqual(len(result["claims"]), 1)
        self.assertIn("неустойка", ai.json.call_args.args[1]["fragments"][0][-1])
        self.assertTrue(result["unknowns"])
        self.assertEqual(len(rows[-1]["original"]), 3609)

    def test_memory(self):
        trace = [
            dict(
                stage="tools",
                events=[
                    dict(
                        tool="find_articles",
                        arguments="срок",
                        status="ok",
                        output=dict(articles=[dict(id="gk:art-43")]),
                    )
                ],
            )
        ]
        self.assertIn("gk:art-43", notebook(trace)[0])
        self.control.limits.update(sources=1, excerpts=25)
        with running(self.control):
            selected = excerpts(
                dict(
                    request=dict(question="срок"),
                    evidence=[
                        dict(point="1", original="срок исполнения"),
                        dict(point="2", original="иное"),
                    ],
                )
            )
        self.assertEqual(selected[0][0], "1")

    def test_window_validation(self):
        with self.assertRaises(ValueError):
            self.settings.save(dict(self.config, reserve=4000))
