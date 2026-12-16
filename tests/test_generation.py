import unittest
from unittest.mock import Mock, patch

from legal.core import Archive
from legal.generation.api import GenerationAPI
from legal.generation.graph import GraphSnapshot
from legal.generation.library import remove, selection
from legal.generation.methods import METHODS
from legal.generation.options import Options
from legal.generation.planner import eligible
from legal.generation.prompts import Prompts, generate
from legal.generation.queue import Queue, recover
from legal.generation.runner import step
from legal.jobs.repository import install
from legal.pipeline import Csv, prepare

ARTICLE = "gk:art-2"
P = ARTICLE + ":p-1"
A = P + ":abz-3"


def node(key, level, text="", *children):
    return dict(id=key, level=level, name=key, text=text, children=list(children))


class GenerationTests(unittest.TestCase):
    def setUp(self):
        self.store = Archive(":memory:")
        self.db = self.store.db
        self.addCleanup(self.db.close)
        install(self.db)
        self.corpus = Mock()
        self.corpus.nav.graph.execute_query.return_value = [
            node("gk:ch-1", "ch", "", ARTICLE),
            node("gk:art-12", "art", "12"),
            node("gk:art-2^1", "art", "2.1"),
            node(ARTICLE, "art", "", P),
            node(P, "p", "Срок", A),
            node(A, "abz", "Возврат"),
        ]
        self.graph = GraphSnapshot(self.corpus, "gk")
        self.options = Options.parse(dict(code="gk", level="p", kind="concepts"))
        self.prompts = Prompts(self.db)
        self.prompt = self.prompts.freeze(self.options)["concepts"]
        self.unit = self.graph.unit(self.graph.nodes[P], "concepts", self.options)
        self.ai = Mock(space="local", model="test")
        self.ai.json.return_value = {"concepts": ["Срок", "срок", "Возврат"]}

    def test_roots_and_subtree(self):
        opt = Options.parse(dict(code="gk", first="2", last="2.1"))
        self.assertEqual([r["id"] for r in self.graph.roots(opt)], [ARTICLE, "gk:art-2^1"])
        self.assertEqual(self.unit["ids"], [P, A])
        self.assertEqual(self.unit["parents"], ["gk:ch-1", ARTICLE])
        self.assertEqual(self.unit["article"], ARTICLE)
        opt.children = False
        self.assertEqual(self.graph.unit(self.graph.nodes[P], "concepts", opt)["ids"], [P])
        self.assertEqual(self.graph.unit(self.graph.nodes[P], "summaries", opt)["ids"], [P, A])
        opt.depth = 1
        self.assertEqual(self.graph.unit(self.graph.nodes[ARTICLE], "summaries", opt)["ids"], [P])
        self.assertIsNone(self.graph.unit(self.graph.nodes["gk:ch-1"], "concepts", opt))
        self.graph.nodes[A]["children"].append(P)
        self.assertEqual([r["id"] for r in self.graph.walk(P)], [P, A])
        opt.level = "a"
        self.assertEqual([r["id"] for r in self.graph.roots(opt)], [A])

    def test_inputs(self):
        for data in [
            dict(root="nk:art-1"),
            dict(kind="bad"),
            dict(level="self"),
            dict(minimum=16),
            dict(depth=-2),
        ]:
            with self.assertRaises(ValueError):
                Options.parse(dict(code="gk", **data))
        with self.assertRaises(ValueError):
            list(self.graph.roots(Options(code="gk", first="12", last="4")))

    def test_versions_and_response(self):
        updated = dict(
            self.prompt, system="Другая инструкция", template="{{node_text}} + {{children_text}}"
        )
        version = self.prompts.save(updated)
        self.assertEqual(self.prompts.freeze(self.options)["concepts"]["id"], version)
        self.options.versions = {"concepts": self.prompt["id"]}
        self.assertEqual(self.prompts.freeze(self.options)["concepts"], self.prompt)
        self.assertEqual(generate(self.ai, self.unit, updated, self.options), ["Срок", "Возврат"])
        self.assertEqual(self.ai.json.call_args.args[1]["source"], f"Срок + [{A}] Возврат")
        with self.assertRaises(ValueError):
            self.prompts.save(dict(updated, template="{{unknown}} {{node_text}}"))
        for kind, value in [
            ("concepts", [None]),
            ("concepts", "ab"),
            ("summary", []),
            ("summary", "   "),
        ]:
            with self.assertRaises(ValueError):
                METHODS["concepts" if kind == "concepts" else "summaries"].validate(
                    {kind: value}, self.options
                )
        self.assertEqual(
            METHODS["summaries"].validate({"summary": "Один  текст"}, self.options), ["Один текст"]
        )

    def test_comparison_read_only(self):
        api = GenerationAPI(self.store, self.corpus, self.ai, False)
        answers = api.handle(
            "/generation/test", dict(options=self.options.model_dump(), prompt=self.prompt)
        )
        self.assertEqual(answers[0]["new"], answers[0]["old"])
        self.assertEqual(self.ai.json.call_count, 2)
        self.corpus.index.connect.assert_not_called()
        self.assertFalse(api.queue.listing())
        for action in ("start", "delete"):
            with self.assertRaises(ValueError):
                api.handle("/generation/" + action, {})

    def test_modes(self):
        meta = dict(version=self.prompt["id"], hash=self.unit["hash"])
        for mode in ("missing", "version", "changed"):
            self.assertFalse(eligible(mode, self.unit, True, meta, self.prompt))
        self.assertTrue(eligible("changed", self.unit, True, {}, self.prompt))
        self.assertTrue(eligible("version", self.unit, True, dict(version=0), self.prompt))
        self.assertFalse(eligible("embed", self.unit, False, None, self.prompt))
        self.assertFalse(eligible("missing", self.unit, False, meta, self.prompt))

    def test_pause_restart_retry(self):
        q = Queue(self.db)
        config = dict(options=self.options.model_dump())
        job = q.start(config, [self.unit] * 2, "plan")["id"]
        with self.assertRaises(ValueError):
            q.start(config, [self.unit], "duplicate")
        row = q.claim()
        q.control(job, "pause")
        q.finish(row, 1, dict(values=["Срок"], reused=0))
        self.assertIsNone(q.claim())
        q.control(job, "resume")
        second = q.claim()
        recover(self.db)
        self.assertEqual(q.listing()[0]["status"], "paused")
        q.control(job, "resume")
        self.assertEqual(q.claim(), second)
        q.finish(second, 1, error="Ошибка")
        self.assertEqual(q.log(job, 0, True)["items"][0]["error"], "Ошибка")
        q.control(job, "retry")
        self.assertEqual(q.claim(), second)
        q.finish(second, 1, dict(values=[], reused=0))
        self.assertEqual(q.listing()[0]["done"], 2)
        self.assertEqual(q.listing()[0]["status"], "done")
        job = q.start(config, [self.unit], "new")["id"]
        q.control(job, "stop")
        self.assertIsNone(q.claim())

    @patch("legal.generation.runner.publish")
    def test_worker_retries_and_embedding_only(self, publish):
        publish.return_value = dict(values=["Срок"], reused=0)
        self.ai.json.side_effect = [{}, dict(concepts=["Срок"])]
        for mode in ("all", "embed"):
            cfg = dict(
                options=dict(self.options.model_dump(), mode=mode),
                prompts={"concepts": self.prompt},
                limits={},
                space="local",
                model="test",
                uuid="run",
            )
            Queue(self.db).start(cfg, [self.unit], "plan")
            self.assertTrue(step(self.db, self.corpus, self.ai))
            self.assertEqual(publish.call_args.args[3], ["Срок"] if mode == "all" else None)
            self.assertEqual(self.ai.json.call_count, 2)

    def summary_job(self, retries):
        opt = Options(code="uk", kind="summaries", short=2, long=4, retries=retries)
        config = dict(
            options=opt.model_dump(), prompts=self.prompts.freeze(opt),
            limits={}, space="local", model="test", uuid="summary",
        )
        unit = dict(self.unit, code="uk", node="uk:art-150", kind="summaries")
        return Queue(self.db).start(config, [unit], "plan")["id"]

    @patch("legal.generation.runner.publish")
    def test_summary_retry_explains_length(self, publish):
        job = self.summary_job(1)
        publish.return_value = dict(values=["Повреждение в состоянии аффекта"], reused=0)
        self.ai.json.side_effect = [
            {"summary": "Причинение повреждения в состоянии аффекта"},
            {"summary": "Повреждение в состоянии аффекта"},
        ]
        with self.assertLogs(level="WARNING") as logs:
            step(self.db, self.corpus, self.ai)
        self.assertIn("uk:art-150", logs.output[0])
        first, second = self.ai.json.call_args_list
        self.assertEqual(first.args[1], second.args[1])
        self.assertIn("5 слов", second.args[0])
        self.assertIn("Сократи", second.args[0])
        self.assertEqual(publish.call_count, 1)
        self.assertEqual(publish.call_args.args[3], ["Повреждение в состоянии аффекта"])
        self.assertEqual(Queue(self.db).log(job, 0, True)["items"], [])

    @patch("legal.generation.runner.publish")
    def test_invalid_summary_keeps_diagnostics_and_skips_publish(self, publish):
        for answer, reason in [
            ({"result": "текст"}, "отсутствует"),
            ({"summary": ["текст"]}, "массив"),
            ({"summary": " "}, "пустое"),
            ({"summary": "Срок"}, "Добавь"),
        ]:
            job = self.summary_job(0)
            self.ai.json.return_value = answer
            with self.assertLogs(level="WARNING"):
                step(self.db, self.corpus, self.ai)
            error = Queue(self.db).log(job, 0, True)["items"][0]["error"]
            self.assertIn(reason, error)
            self.assertIn("Ответ модели", error)
        publish.assert_not_called()

    @patch("legal.generation.library.records")
    def test_shared_vector_and_confirmation(self, records):
        records.return_value = [dict(id="shared", node=n, text="Срок") for n in (P, A)]
        data = dict(code="gk", kind="concepts")
        all_rows = selection(None, data)
        self.assertEqual(all_rows["vectors"], 1)
        subset = dict(data, selected=[all_rows["rows"][0]["key"]])
        preview = selection(None, subset)
        self.assertEqual((preview["count"], preview["vectors"]), (1, 0))
        from unittest.mock import MagicMock

        index = MagicMock()
        with self.assertRaises(ValueError):
            remove(index, dict(subset, token=all_rows["token"], confirm="gk"))
        with self.assertRaises(ValueError):
            remove(index, dict(subset, token=preview["token"], confirm="nk"))

    def test_csv_preserves_nodes(self):
        rows = [dict(node_id=n, concept="Срок") for n in (P, A)]
        grouped = prepare("concepts", Csv.load("concepts", Csv.dump("concepts", rows)))
        item = next(iter(grouped.values()))
        self.assertEqual(item["ids"], {ARTICLE})
        self.assertEqual(item["nodes"], {P, A})
