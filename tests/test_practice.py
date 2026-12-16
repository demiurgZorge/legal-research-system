import json
import unittest
from unittest.mock import Mock, patch

from legal.agent.runner import ResearchAgent
from legal.core import Archive
from legal.corpus import ExistingCorpus
from legal.practice.api import ROOT, handle
from legal.practice.schema import Document, parse


class PracticeTest(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((ROOT / "example.json").read_text(encoding="utf8"))
        self.ai = Mock(space="test", model="local", max_rounds=8)
        self.corpus = ExistingCorpus({"postgres": "fake"}, self.ai)
        self.corpus.nav.graph.execute_query = Mock(return_value=[])
        self.corpus.index.connect = Mock(
            side_effect=AssertionError("unexpected DB access")
        )

    def test_contract(self):
        schema = json.loads((ROOT / "practice.schema.json").read_text(encoding="utf8"))
        self.assertEqual(schema, Document.model_json_schema())
        self.assertEqual(parse(self.data).nodes, ["gk:art-314", "gk:art-366"])
        self.data["positions"] *= 2
        with self.assertRaisesRegex(ValueError, "Повторяется"):
            parse(self.data)

    def test_excerpt_required(self):
        self.data["positions"][0]["excerpts"] = []
        with self.assertRaisesRegex(ValueError, "positions.0.excerpts"):
            parse(self.data)

    def test_missing_node_and_readonly(self):
        with self.assertRaisesRegex(ValueError, "Нет в графе"):
            handle(self.corpus, False, "/practice/preview", dict(document=self.data))
        with self.assertRaisesRegex(ValueError, "allow_import"):
            handle(self.corpus, False, "/practice/import", dict(document=self.data))
        self.ai.vector.assert_not_called()

    @patch("legal.practice.agent.read")
    @patch("legal.practice.search.search")
    def test_shortlist_requires_read(self, search, read):
        doc = self.data.copy()
        position = doc.pop("positions")[0]
        key = doc["id"] + "/" + position["id"]
        search.return_value = [
            dict(
                position_id=key,
                year="2019",
                question=position["question"],
                nodes=position["nodes"],
            )
        ]
        read.return_value = dict(document=doc, position=position, revision="abcd")
        self.ai.vector.return_value = [1, 0]
        self.ai.json.side_effect = [
            {},
            {},
            dict(claims=[dict(text="Вывод", sources=[1])]),
        ]
        done = dict(content="готово")
        self.ai.decide.side_effect = [
            done,
            dict(
                tool_calls=[
                    dict(
                        type="function",
                        function=dict(
                            name="read_practice", arguments=dict(position_id=key)
                        ),
                    )
                ]
            ),
            done,
        ]
        self.corpus.retrieve = Mock(return_value=[])
        self.corpus.lexical = Mock(return_value=[])
        store = Archive(":memory:")
        self.addCleanup(store.db.close)
        agent = ResearchAgent(store, self.ai, self.corpus)
        self.assertEqual(agent.ask("ставка", "one", "gk")["evidence"], [])
        self.assertIn(key, str(self.ai.decide.call_args))
        report = agent.ask("ставка", "two", "gk")
        read.assert_called_once_with(self.corpus.index, key, "gk")
        self.assertEqual(report["claims"][0]["sources"], [1])
        self.assertEqual(
            report["evidence"][0]["original"], position["excerpts"][0]["quote"]
        )
        fragments = self.ai.json.call_args.args[1]["fragments"]
        self.assertIn(doc["source"], fragments[0][2])
        self.assertNotIn(position["conclusion"], str(fragments))
