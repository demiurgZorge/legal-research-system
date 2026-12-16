"""Сборка отдельных запросов. Никогда не изменяет полные источники LangGraph."""

from ..values import encode
from .budget import Budget
from .memory import excerpt, words
from .monitor import monitor


class ContextManager:
    def __init__(self, ai):
        self.ai = ai
        self.budget = Budget(ai)

    def json(self, stage, system, data):
        request = self.pack(stage, system, data)
        with request.watch():
            answer = self.ai.json(system, request.data)
        return answer, request

    def decide(self, stage, system, data, turns, tools, cuts):
        request = self.pack(stage, system, data, turns, tools, cuts)
        with request.watch():
            reply = self.ai.decide(request.messages, tools)
        return reply, request

    def pack(self, stage, system, data, turns=(), tools=(), cuts=()):
        return Request(self.budget, stage, system, dict(data), list(turns), tools, list(cuts))


class Request:
    def __init__(self, budget, stage, system, data, turns, tools, cuts):
        self.stage, self.system, self.data, self.turns, self.tools = (
            stage,
            system,
            data,
            turns,
            tools,
        )
        self.budget, self.cuts = budget, cuts
        self.parts = budget.measure(system, data, turns, tools)
        self.before = sum(self.parts.values())
        self.fit()
        self.parts = budget.measure(system, self.data, self.turns, tools)
        self.estimate = sum(self.parts.values())
        self.messages = [
            dict(role="system", content=system),
            dict(role="user", content=encode(self.data)),
            *self.turns,
        ]
        if self.estimate > budget.available:
            with self.watch():
                raise ValueError(
                    f"Контекст не помещается · оценка {self.estimate}, доступно {budget.available}. Сократите запрос или проверьте окно модели в настройках."
                )

    def watch(self):
        meta = dict(
            estimate=self.estimate,
            before=self.before,
            parts=self.parts,
            cuts=self.cuts,
            counter="tokenizer.json" if self.budget.tokenizer else "UTF-8",
        )
        return monitor(
            self.stage,
            meta,
            dict(system=self.system, **self.data, turns=self.turns, tools=self.tools),
        )

    def fit(self):
        def overflow():
            return sum(self.parts.values()) - self.budget.available

        def update(key, value):
            if key == "turns":
                self.turns = value
            else:
                self.data[key] = value
            self.parts[key] = self.budget.count(value)

        if overflow() <= 0:
            return
        while overflow() > 0 and self.turns:
            i = next((i for i, v in enumerate(self.turns) if i and v["role"] == "assistant"), None)
            if not i:
                break
            update("turns", self.turns[i:])
            self.cuts.append("Убран ранний раунд инструментов")
        for key, label in (
            ("history", "История дела"),
            ("practice", "Судебная практика"),
            ("candidates", "Кандидаты"),
            ("memory", "Сводка"),
            ("excerpts", "Выдержки"),
            ("menu", "Обзор"),
        ):
            items = self.data.get(key, [])
            if not items or overflow() <= 0:
                continue
            count = len(items)
            minimum = 1 if key == "menu" else 0
            while len(items) > minimum and overflow() > 0:
                n = max(minimum, int(len(items) * (1 - overflow() / max(1, self.parts[key]))))
                items = items[-n:] if key in ("history", "memory") and n else items[:n]
                update(key, items)
            if count != len(items):
                self.cuts.append(f"{label} · осталось {len(items)} из {count}")
        for key, label in (
            ("case_outline", "Оглавление"),
            ("research_note", "Заметка"),
            ("qualification", "Разбор вопроса"),
        ):
            if overflow() > 0 and key in self.data:
                self.data.pop(key)
                self.parts.pop(key)
                self.cuts.append("Исключено · " + label)
        if overflow() > 0 and self.turns:
            # Сохраняем пары и идентификаторы последнего раунда.
            group = []
            for msg in self.turns:
                if msg["role"] == "tool" and len(msg["content"]) > 320:
                    msg = dict(
                        msg, content=encode(dict(truncated=True, excerpt=msg["content"][:280]))
                    )
                group.append(msg)
            update("turns", group)
            self.cuts.append("Сокращены результаты последнего раунда")
        if overflow() > 0 and "fragments" in self.data:
            original = self.data["fragments"]
            terms = words(self.data["question"])
            size = max(len(row[-1]) for row in original)
            while overflow() > 0 and size > 160:
                size = max(
                    160,
                    min(
                        size - 1, int(size * 0.8 * max(0, 1 - overflow() / self.parts["fragments"]))
                    ),
                )
                update("fragments", [[*r[:-1], excerpt(r[-1], size, terms)] for r in original])
            self.cuts.append(f"Источники представлены выдержками до {size} символов")
            rows = self.data["fragments"]
            while overflow() > 0 and len(rows) > 1:
                update("fragments", rows[: max(1, int(len(rows) * 0.8))])
                rows = self.data["fragments"]
            if len(rows) < len(original):
                self.cuts.append(f"Включено источников {len(rows)} из {len(original)}")
