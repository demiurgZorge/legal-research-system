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
            fields={k: asdict(f) for k, f in FIELDS.items()},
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
        if values["reading"] > values["candidates"]:
            raise ValueError("Первое чтение не может превышать размер обзора")
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO workspace_settings VALUES(1,?)", (encode(values),)
            )
        return self.panel()
