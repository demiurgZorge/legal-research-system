import json
import unittest
from unittest.mock import Mock

from legal.agent.prompts import ANSWER, PICK
from legal.agent.runner import ResearchAgent
from legal.storage.archive import Archive


def command(name, **args):
    return dict(type="function", function=dict(name=name, arguments=json.dumps(args)))


def calls(*items):
    return dict(content=None, tool_calls=list(items))


class AgentTests(unittest.TestCase):
    def setUp(self):
        self.store = Archive(":memory:")
        self.addCleanup(self.store.db.close)
        self.ai = Mock(model="local", space="unit", max_rounds=5)
        self.ai.vector.return_value = [1, 0]
        self.ai.json.side_effect = self.respond
        self.corpus = Mock()
        self.corpus.retrieve.return_value = []
        self.corpus.lexical.return_value = []
        self.corpus.call.side_effect = self.tool
        self.agent = ResearchAgent(self.store, self.ai, self.corpus)

    def respond(self, task, data):
        if task == PICK:
            return dict(numbers=[])
        if task == ANSWER:
            return dict(claims=[dict(text="Вывод", sources=[1]), dict(text="Нет", sources=[42])])
        return dict(terms=["поиск"])

    def tool(self, name, args):
        if name == "find_articles":
            return dict(status="ok", articles=[dict(id="tk:art-2", title="Срок")])
        if name == "get_text":
            return dict(status="ok", text="Проверяемый текст")
        if name == "get_appendix_table":
            return dict(
                status="ok",
                appendix_number="4",
                table_number=1,
                rows=[dict(row_number=2, cells=["значение", "25"])],
            )
        raise AssertionError(name)

    def test_model_changes_plan_after_result(self):
        def decide(messages, tools):
            if messages[-1]["role"] == "user":
                return calls(command("find_articles", query="Срок"))
            if (
                "tk:art-2" in messages[-1]["content"]
                and "Проверяемый" not in messages[-1]["content"]
            ):
                return calls(command("get_text", node_id="tk:art-2"))
            return dict(content="Достаточно")

        self.ai.decide.side_effect = decide
        r = self.agent.ask("Тест", code="tk")
        self.assertEqual(r["steps"], 3)
        self.assertEqual(r["evidence"][0]["point"], "tk:art-2")
        self.assertEqual(len(r["claims"]), 1)
        self.assertEqual(self.corpus.call.call_args_list[0].args[1]["sources"], ["tk"])
        self.assertEqual([s["stage"] for s in r["trace"]].count("tools"), 2)
        self.assertEqual(self.store.history("default")[0]["trace"], r["trace"])

    def test_rejects_write_scope_and_invalid_args(self):
        self.ai.decide.side_effect = [
            calls(
                command("import"),
                command("get_text", node_id="gk:art-1"),
                command("get_text"),
                command("get_appendix_table", table_id=4),
            ),
            dict(content="Завершено"),
        ]
        r = self.agent.ask("Тест", code="tk")
        self.corpus.call.assert_not_called()
        self.assertFalse(r["claims"])
        self.assertEqual(
            len([m for m in self.ai.decide.call_args.args[0] if m["role"] == "tool"]), 4
        )
        self.assertEqual(
            len(
                {m["tool_call_id"] for m in self.ai.decide.call_args.args[0] if m["role"] == "tool"}
            ),
            4,
        )

    def test_repeat_halts(self):
        self.ai.decide.return_value = calls(command("find_articles", query="срок"))
        r = self.agent.ask("Тест")
        self.assertEqual(r["stop"], "repeated")
        self.assertFalse(r["claims"])
        self.corpus.call.assert_called_once()

    def test_last_call_runs_at_limit(self):
        self.ai.max_rounds = 1
        self.ai.decide.return_value = calls(command("get_appendix_table", table_id=2))
        r = ResearchAgent(self.store, self.ai, self.corpus).ask("Тест", code="nk")
        self.assertEqual(r["stop"], "limit")
        self.assertEqual(r["evidence"][0]["original"], "значение | 25")
        self.assertEqual(len(r["claims"]), 1)

    def test_state_isolated(self):
        self.ai.decide.side_effect = [
            calls(command("get_text", node_id="tk:art-1")),
            dict(content="OK"),
            dict(content="OK"),
        ]
        self.agent.ask("Первый", "a")
        second = self.agent.ask("Второй", "b")
        self.assertEqual(second["evidence"], [])
        self.assertEqual(second["steps"], 1)
        self.assertNotIn("Первый", str(self.ai.decide.call_args))
