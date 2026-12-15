"""Параметры новых исследований. Границы общие для HTTP и формы настроек."""

import json
from dataclasses import asdict, dataclass

from ..values import encode


@dataclass(frozen=True)
class Field:
    title: str
    low: int
    high: int
    default: int
    help: str


FIELDS = {
    "rounds": Field(
        "Раунды агента",
        1,
        50,
        8,
        "Один раунд — один выбор следующего действия моделью. После последнего пакета инструментов агент формирует ответ.",
    ),
    "calls": Field(
        "Инструментов за раунд",
        1,
        12,
        5,
        "Лишние вызовы в пакете пропускаются. Повтор всех запросов останавливает поиск раньше.",
    ),
    "candidates": Field(
        "Статей в обзоре", 1, 100, 40, "Максимум разных статей после объединения поисковой выдачи."
    ),
    "reading": Field(
        "Статей для первого чтения",
        1,
        15,
        5,
        "Сколько полных текстов можно открыть сразу. Большие значения занимают контекст модели.",
    ),
    "history": Field(
        "Предыдущих вопросов",
        0,
        10,
        3,
        "Вопросы и выводы из этого дела. Ноль отключает передачу истории.",
    ),
    "chat_timeout": Field(
        "Ожидание LLM, с", 10, 3600, 300, "Таймаут одного сетевого вызова модели, а не всей задачи."
    ),
    "embed_timeout": Field(
        "Ожидание эмбеддинга, с", 5, 600, 60, "Таймаут одного запроса к сервису эмбеддингов."
    ),
}

CONTEXT_FIELDS = {
    "window": Field(
        "Окно модели, токены",
        4096,
        524288,
        16384,
        "Укажите размер контекста загруженной модели в LM Studio.",
    ),
    "reserve": Field(
        "Резерв ответа, токены", 128, 65536, 2048, "Передаётся как max_tokens для каждого вызова."
    ),
    "margin": Field(
        "Запас на шаблон, токены",
        128,
        32768,
        1024,
        "Допуск на разницу токенизаторов и форматирование чата.",
    ),
    "round_candidates": Field(
        "Кандидатов в следующих раундах",
        0,
        100,
        8,
        "После первого выбора оставляем начало поисковой выдачи. Выбранные статьи сохраняются отдельно.",
    ),
    "exchange": Field(
        "История вызовов, символы",
        0,
        100000,
        14000,
        "Удаляем старые пары вызовов и ответов целиком. Последний раунд сохраняется, пока помещается.",
    ),
    "tool_chars": Field(
        "Один результат, символы",
        300,
        64000,
        7000,
        "Ограничивает копию ответа инструмента для модели. Оригинал остаётся в деле.",
    ),
    "excerpts": Field(
        "Выдержки, символы", 0, 120000, 10000, "Общий объём текстов для выбора следующего действия."
    ),
    "sources": Field(
        "Источников в выдержках",
        1,
        100,
        30,
        "Приоритет у совпадений с вопросом и свежих источников.",
    ),
    "memory": Field(
        "Сводка работы, символы",
        0,
        16000,
        2400,
        "Последние действия и найденные адреса после сокращения истории.",
    ),
    "documents": Field(
        "Документов на старте",
        0,
        30,
        6,
        "Ноль исключает начальный обзор дела. Инструменты чтения остаются доступны.",
    ),
    "summary_chars": Field(
        "Резюме одного документа, символы", 0, 3000, 300, "В первоначальном оглавлении дела."
    ),
    "note_chars": Field(
        "Заметка к заключению, символы", 0, 20000, 2000, "Итог проверки перед формированием ответа."
    ),
    "depth": Field(
        "Глубина трассы, переходы",
        1,
        10,
        4,
        "Максимальное число последовательных отсылок REFERENCES.",
    ),
    "visits": Field(
        "Проверок связей", 1, 200, 30, "Максимальное число обращений к графу за одну трассу."
    ),
}
FIELDS.update(CONTEXT_FIELDS)
DEFAULTS = {key: f.default for key, f in FIELDS.items()}


class Settings:
    def __init__(self, db, ai):
        self.db = db
        self.defaults = dict(DEFAULTS)
        configured = getattr(ai, "max_rounds", None)
        if type(configured) is int:
            self.defaults["rounds"] = configured

    def values(self):
        row = self.db.execute("SELECT value FROM workspace_settings WHERE id=1").fetchone()
        return {**self.defaults, **json.loads(row[0])} if row else self.defaults.copy()

    def panel(self):
        return dict(
            fields={k: dict(asdict(f), context=k in CONTEXT_FIELDS) for k, f in FIELDS.items()},
            values=self.values(),
            defaults=self.defaults,
        )

    def save(self, values):
        if not isinstance(values, dict) or values.keys() != FIELDS.keys():
            raise ValueError("Заполните все настройки")
        for key, field in FIELDS.items():
            v = values[key]
            if type(v) is not int or not field.low <= v <= field.high:
                raise ValueError(f"{field.title} · от {field.low} до {field.high}")
        if values["window"] - values["reserve"] - values["margin"] < 2048:
            raise ValueError("Оставьте хотя бы 2048 токенов на входной запрос")
        if values["reading"] > values["candidates"]:
            raise ValueError("Первое чтение не может превышать размер обзора")
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO workspace_settings VALUES(1,?)", (encode(values),)
            )
        return self.panel()
