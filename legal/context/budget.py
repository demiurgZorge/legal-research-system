"""Счётчик работает локально. Фактическую статистику возвращает сервер модели."""

from functools import lru_cache
from math import ceil

from ..jobs.context import limit
from ..values import encode


@lru_cache(maxsize=2)
def tokenizer(path):
    try:
        from tokenizers import Tokenizer

        model = Tokenizer.from_file(path)
        model.no_truncation()
        model.no_padding()
        return model
    except Exception as exc:
        raise ValueError(
            "Для local.tokenizer_file нужен пакет tokenizers и локальный tokenizer.json модели"
        ) from exc


class Budget:
    def __init__(self, model):
        path = getattr(model, "tokenizer_file", None)
        self.tokenizer = tokenizer(path) if isinstance(path, str) and path else None

    @property
    def available(self):
        return limit("window") - limit("reserve") - limit("margin")

    def count(self, value):
        text = value if isinstance(value, str) else encode(value)
        if self.tokenizer:
            return len(self.tokenizer.encode(text, add_special_tokens=False).ids)
        return ceil(len(text.encode("utf-8")) / 2.5)

    def measure(self, system, data, turns, tools):
        parts = {"system": self.count(system)}
        parts.update({k: self.count(v) for k, v in data.items()})
        if tools:
            parts["tools"] = self.count(tools)
        if turns:
            parts["turns"] = self.count(turns)
        parts["format"] = 20 + len(data) * 6 + len(turns) * 6
        return parts
