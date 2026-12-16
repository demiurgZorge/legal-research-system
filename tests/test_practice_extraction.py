import json
import tempfile
import unittest
from base64 import b64encode
from pathlib import Path
from unittest.mock import Mock

from legal.adapters import LocalAI
from legal.core import Archive
from legal.jobs.repository import Jobs, install
from legal.jobs.worker import Worker
from legal.practice.extraction import analyze
from legal.practice.schema import parse
from legal.practice.source import load_source, windows
from legal.settings import load


def response(first=1, last=2):
    position = dict(
        question="Вопрос",
        conclusion="Пересказ",
        conditions=[],
        facts=[],
        court_error=None,
        outcome=None,
        queries=[],
        nodes=["gk:art-366"],
        references=[],
        ranges=[[first, last]],
    )
    result = dict(
        document=dict(
            kind="review", category="Споры", year=2019, title="Обзор", source="Журнал"
        ),
        positions=[position],
    )
    return dict(choices=[dict(message=dict(content=json.dumps(result)))])


class PracticeExtraction(unittest.TestCase):
    def setUp(self):
        self.ai = LocalAI(
            dict(
                model="chat",
                chat_url="chat",
                embedding_model="embed",
                embedding_url="vectors",
            ),
            practice=dict(base_url="http://example.test/v1/", model="qwen/qwen3.8-27b"),
        )
        self.ai.post = Mock(return_value=response())
        self.payload = dict(
            name="Обзор.txt",
            content=b64encode("Первая строка\nВторая строка".encode()).decode(),
            dialog="default",
        )

    def test_profile_from_legacy_and_override(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "config.toml"
            (path.parent / "old.toml").write_text("""
[llm4]
base_url="chat"
model="small"
[llm5]
base_url="practice"
model="large"
[memory]
embedding_db_url=""
neo4j_uri=""
gk_database=""
neo4j_user=""
neo4j_password=""
""")
            path.write_text('legacy_file="old.toml"\n[llm5]\nmodel="new"\n')
            cfg = load(path)
            self.assertEqual(cfg["llm5"], dict(base_url="practice", model="new"))
            self.assertEqual(cfg["local"]["model"], "small")

    def test_profile_and_source(self):
        result = analyze(self.ai, self.payload)
        doc = parse(result["document"])
        self.assertEqual(doc.coverage, "partial")
        quote = doc.positions[0].excerpts[0]
        self.assertEqual(quote.quote, "Первая строка\nВторая строка")
        self.assertEqual(quote.locator, "Строка 1 — Строка 2")
        url, payload, _, timeout = self.ai.post.call_args.args
        self.assertEqual(url, "http://example.test/v1/chat/completions")
        self.assertEqual(payload["model"], "qwen/qwen3.8-27b")
        self.assertEqual(timeout, 1800)
        self.assertEqual((self.ai.model, self.ai.space), ("chat", "embed"))

    def test_no_fallback(self):
        self.ai.practice = {}
        with self.assertRaisesRegex(ValueError, "llm5"):
            analyze(self.ai, self.payload)
        self.ai.post.assert_not_called()

    def test_bad_ranges_retry_once(self):
        self.ai.post.return_value = response(1, 3)
        with self.assertRaisesRegex(ValueError, "Диапазон"):
            analyze(self.ai, self.payload)
        self.assertEqual(self.ai.post.call_count, 2)

    def test_partial_draft_with_warning(self):
        self.payload["content"] = b64encode(b"line\n" * 500).decode()
        _, lines = load_source("x.txt", self.payload["content"])
        self.assertEqual(len(list(windows(lines))), 2)
        self.ai.post.side_effect = [response(), response(0, 0), response(0, 0)]
        draft = analyze(self.ai, self.payload)
        self.assertEqual(len(draft["document"]["positions"]), 1)
        self.assertIn("часть 2", draft["warnings"][0])

    def test_queue_duplicate_and_cleanup(self):
        store = Archive(":memory:")
        self.addCleanup(store.db.close)
        install(store.db)
        jobs = Jobs(store.db)
        kind = "practice/analyze"
        task = jobs.submit(kind, self.payload, {}, "first")
        self.assertTrue(
            jobs.submit(kind, dict(self.payload, dialog="other"), {}, "second")[
                "duplicate"
            ]
        )
        Worker(store, self.ai, None).perform(store, jobs, jobs.claim())
        self.assertEqual(jobs.result(task["id"])["document"]["title"], "Обзор")
        self.assertEqual(store.db.execute("select input from jobs").fetchone()[0], "{}")
