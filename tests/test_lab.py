import unittest
from unittest.mock import Mock

from legal.context.monitor import record_usage
from legal.core import Archive
from legal.jobs.api import Workspace
from legal.jobs.repository import install
from legal.jobs.worker import Worker
from legal.lab.inventory import coverage
from legal.lab.ranking import combine, evaluate, expand
from legal.lab.search import Comparison
from legal.lab.settings import DEFAULTS, question, validate

A, B, C = "gk:art-1", "gk:art-2", "gk:art-3"


class LabTests(unittest.TestCase):
    def setUp(self):
        self.ai = Mock(model="test", space="unit", max_rounds=8, tokenizer_file=None)
        self.ai.vector.return_value = [1, 0]
        self.corpus = Mock()
        self.corpus.nav.titles.return_value = {A: "Срок"}
        self.corpus.call.return_value = dict(status="ok", articles=[dict(id=A, title="Срок")])
        self.corpus.index.concepts.return_value = [
            dict(concept_id="a", article_ids=[A, B], concept="срок", distance=0.2)
        ]
        self.corpus.index.summaries.return_value = [
            dict(article_id=B, point_id=B, summary="срок", distance=0.15)
        ]
        self.corpus.index.rows.return_value = []
        self.item = dict(query="срок", code="gk", required=[A], optional=[B], excluded=[C])

    def test_inventory_counts_only_graph_articles_and_explicit_fragments(self):
        nodes = [dict(id=x, level="art", has_text=False) for x in (A, B)]
        nodes.extend(
            [
                dict(id=A + ":p-1", level="p", has_text=True),
                dict(id=A + ":p-1:a-1", level="a", has_text=True),
                dict(id=A + ":p-2", level="p", has_text=False),
            ]
        )
        counts = coverage(
            nodes,
            [dict(model="a", article_ids=[A, A, C])],
            [dict(model="b", point_id=A, article_id=A, source_node_ids=[A + ":p-1"])],
            "gk",
            "a",
        )
        self.assertEqual(counts["missingConcepts"], [B])
        self.assertEqual(counts["missingSummaries"], [B])
        self.assertEqual(counts["missingParts"], [A + ":p-1:a-1"])
        self.assertEqual(counts["models"]["summaries"], {"b": 1})

    def test_validate(self):
        for row in [
            dict(required=[]),
            dict(required=["gk:art-1:p-1"]),
            dict(required=["nk:art-1"]),
            dict(optional=[A]),
        ]:
            with self.assertRaises(ValueError):
                question({**self.item, **row})
        for invalid in [dict(depth=8), dict(k=0), dict(review=True), dict(title=3)]:
            with self.assertRaises(ValueError):
                validate({**DEFAULTS, **invalid})

    def test_metrics_and_weighted_rank(self):
        data = evaluate([B, C, A], self.item, 2)
        self.assertEqual(data["recall"], 0)
        self.assertEqual(data["precision"], 0.5)
        self.assertEqual(data["positions"][A], 3)
        self.assertEqual(data["errors"], [C])
        self.assertIsNone(evaluate([], self.item, 3)["precision"])
        groups = dict(title=[A], concept=[B, A], summary=[B])
        self.assertEqual(combine(groups, dict(DEFAULTS, weight_summary=0))[0], A)
        self.assertEqual(combine(groups, dict(DEFAULTS, weight_title=0))[0], B)

    def test_expansion_bounds_and_cycles(self):
        repo = Mock()
        repo.concepts.side_effect = [
            [dict(code="gk", id="1", concept="x", article_ids=[A, B, "nk:art-1"])],
            [dict(code="gk", id="2", concept="y", article_ids=[B, A, C])],
        ]
        results = expand(repo, [A], set(), ["gk"], "unit", dict(DEFAULTS, depth=2))
        self.assertEqual(list(results), [B, C])
        self.assertEqual(results[C]["depth"], 2)
        self.assertEqual(results[C]["via"], [B + " → y"])

    def test_threshold_and_no_model_review(self):
        result = Comparison(self.corpus, self.ai, dict(DEFAULTS, concept_distance=0.1)).run(
            self.item
        )
        self.assertFalse(result["ranks"]["concept"])
        self.assertEqual(result["ranks"]["summary"], [B])
        self.ai.json.assert_not_called()
        self.ai.vector.assert_called_once_with("срок")

    def test_worker_snapshot_history_and_review(self):
        store = Archive(":memory:")
        self.addCleanup(store.db.close)
        install(store.db)
        api = Workspace(store, self.ai, self.corpus, False)

        def reply(prompt, data):
            self.assertNotIn("required", data)
            record_usage(dict(usage=dict(prompt_tokens=18, completion_tokens=3)))
            return dict(numbers=[1, 1, 555])

        self.ai.json.side_effect = reply
        self.corpus.index.rows.side_effect = lambda sql, *args: (
            [dict(article_id=A, point_id=A, summary="срок")] if "DISTINCT ON" in sql else []
        )
        item = api.handle("/lab/question", self.item)[0]
        api.handle("/lab/question", dict(self.item, query="Второй"))
        api.handle("/lab/settings", dict(settings=dict(DEFAULTS, review=20)))
        req = dict(kind="lab", token="test", input=dict(dialog="Дело", batch=True))
        started = api.handle("/jobs/start", req)
        self.assertTrue(api.handle("/jobs/start", req)["duplicate"])
        api.handle("/lab/question", dict(item, query="Изменение"))
        api.handle("/lab/settings", dict(settings=DEFAULTS))
        Worker(store, self.ai, self.corpus).perform(store, api.jobs, api.jobs.claim())
        result = api.jobs.result(started["id"])
        self.assertEqual(result["settings"]["review"], 20)
        self.assertEqual(result["results"][0]["question"]["query"], "срок")
        self.assertEqual(result["results"][0]["ranks"]["review"], [A])
        self.assertEqual(result["results"][0]["usage"]["prompt_tokens"], 18)
        self.assertEqual(result["averages"]["review"]["count"], 2)
        self.assertEqual(api.handle("/lab/state", {})["runs"][0]["status"], "done")
        self.assertFalse(store.db.execute("SELECT 1 FROM runs").fetchone())
