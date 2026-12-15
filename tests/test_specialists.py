import unittest
from unittest.mock import Mock, patch

from legal.agent.runner import ResearchAgent
from legal.agent.specialists.commands import direct
from legal.agent.specialists.path import PathAgent
from legal.agent.tools.dispatch import Dispatcher
from legal.storage.archive import Archive


class SpecialistsTests(unittest.TestCase):
    def setUp(self):
        self.store = Archive(":memory:")
        self.addCleanup(self.store.db.close)
        self.ai = Mock(model="local", space="test", max_rounds=3)
        self.corpus = Mock()
        self.agent = ResearchAgent(self.store, self.ai, self.corpus)

    def test_article_no_case_no_llm(self):
        self.corpus.call.return_value = dict(status="ok", text="Подлинный текст")
        with (
            patch.object(self.store, "history", side_effect=AssertionError),
            patch.object(self.store.documents, "outline", side_effect=AssertionError),
        ):
            report = self.agent.ask("Найди статью 43", "А", "gk")
        self.corpus.call.assert_called_once_with("get_text", dict(node_id="gk:art-43"))
        self.assertEqual(report["evidence"][0]["original"], "Подлинный текст")
        self.assertFalse(self.ai.mock_calls)
        self.assertIsNone(direct("Найди статью 43 и объясни её применение", "gk"))
        self.assertEqual(
            direct("Процитируй пункт 2 статьи 43 ГК РБ", None)["args"]["node_id"], "gk:art-43:p-2"
        )
        self.assertEqual(direct("Найди статью 43", None)["tool"], "clarify")

    def test_document(self):
        self.store.documents.insert(
            "а", "Иск.docx", "x", b"f", [("Абзац 1", "Данные"), ("Абзац 2", "Цитата")]
        )
        a = self.agent.ask("Процитируй фрагмент 2 документа «Иск.docx»", "а")
        self.assertEqual(a["evidence"][0]["original"], "Цитата")
        b = self.agent.ask("Процитируй фрагмент 2 документа №1", "б")
        self.assertFalse(b["evidence"])
        self.assertFalse(self.ai.mock_calls)

    def test_chain(self):
        edges = {"gk:art-1": ["gk:art-2:p-1", "tk:art-4"], "gk:art-2": ["gk:art-1", "gk:art-3"]}

        def refs(tool, args):
            node = args["node_id"]
            return dict(
                status="ok",
                references=[dict(source_id=node, target_id=t) for t in edges.get(node, [])],
            )

        self.corpus.call.side_effect = refs
        result = self.agent.ask("Построй трассу от статьи 1 до статьи 3 ГК", code="gk")
        self.assertEqual(result["special_result"]["path"], ["gk:art-1", "gk:art-2", "gk:art-3"])
        self.assertFalse(self.ai.mock_calls)
        self.assertEqual(self.corpus.call.call_count, 2)
        with patch("legal.agent.specialists.path.limit", return_value=1):
            limited = PathAgent(self.corpus).run(["gk"], "gk:art-1", "gk:art-3")
        self.assertIn("лимит", limited["message"])
        with self.assertRaises(ValueError):
            Dispatcher(self.store, self.ai, self.corpus).execute(
                "quote_article", dict(node_id="tk:art-2"), dict(scope=["gk"], dialog="а")
            )
