import re

from ..sources import SOURCES

# Название, минимум, максимум, исходное значение, шаг
FIELDS = {
    "titles": ("Статей по заголовку", 1, 100, 30, 1),
    "concepts": ("Понятий в поиске", 1, 100, 15, 1),
    "summaries": ("Статей по резюме", 1, 100, 50, 1),
    "concept_distance": ("Расстояние для понятий ≤", 0, 2, 2, 0.01),
    "summary_distance": ("Расстояние для резюме ≤", 0, 2, 2, 0.01),
    "depth": ("Переходов через общие понятия", 0, 3, 1, 1),
    "width": ("Новых статей за переход", 1, 100, 25, 1),
    "weight_title": ("Вес заголовков", 0, 10, 1, 0.1),
    "weight_concept": ("Вес понятий", 0, 10, 1, 0.1),
    "weight_summary": ("Вес резюме", 0, 10, 1, 0.1),
    "weight_related": ("Вес связей", 0, 10, 0.5, 0.1),
    "review": ("Резюме для LLM · 0 выключает обзор", 0, 100, 0, 1),
    "k": ("Статей для оценки (K)", 1, 100, 10, 1),
}
DEFAULTS = {k: v[3] for k, v in FIELDS.items()}


def validate(values):
    if not isinstance(values, dict) or values.keys() != FIELDS.keys():
        raise ValueError("Проверьте комплект параметров")
    for key, (label, low, high, _, step) in FIELDS.items():
        value = values[key]
        if (
            type(value) not in (int, float)
            or not low <= value <= high
            or (step == 1 and type(value) != int)
        ):
            raise ValueError(f"{label} · допустимо от {low} до {high}")
    if not any(v for k, v in values.items() if k.startswith("weight_")):
        raise ValueError("Задайте хотя бы один ненулевой вес")
    return values


def article_id(value):
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"[a-z]+:art-\d+(?:[.^]\d+)*", value)
        or value.split(":")[0] not in SOURCES
    ):
        raise ValueError("Ожидается адрес статьи, например gk:art-366")
    return value


def question(data, graded=True):
    query = str(data.get("query", "")).strip()
    code = data.get("code", "")
    if not query or len(query) > 4000 or (code and code not in SOURCES):
        raise ValueError("Укажите вопрос до 4000 символов и проверьте кодекс")
    item = dict(query=query, code=code, note=str(data.get("note", ""))[:4000])
    seen = set()
    for key in ("required", "optional", "excluded"):
        ids = list(dict.fromkeys(article_id(x) for x in data.get(key, [])))
        if seen.intersection(ids) or any(code and not x.startswith(code + ":") for x in ids):
            raise ValueError("Проверьте кодекс и пересечение списков статей")
        item[key] = ids
        seen.update(ids)
    if graded and not item["required"]:
        raise ValueError("Укажите обязательные статьи")
    return item
