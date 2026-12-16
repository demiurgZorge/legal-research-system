"""Каждая методика определяет контракт ответа и адаптер записи."""

from .normalize import normalize


class Concepts:
    label = "Понятия"
    instruction = "Извлеки краткие юридические понятия (1–4 слова) из целевого текста. Нормализуй форму, исключи повторы и общие слова. Не переноси понятия из контекста."
    schema = '{"concepts":["понятие"]}'

    def constraint(self, options):
        return f"Количество понятий от {options.minimum} до {options.maximum}. Если минимум равен нулю, допустим пустой массив."

    def validate(self, result, options):
        items = result.get("concepts")
        if not isinstance(items, list) or any(
            not isinstance(x, str) or not normalize(x) for x in items
        ):
            raise ValueError("Ожидается массив непустых строк concepts")
        unique = {}
        for text in items:
            unique.setdefault(normalize(text), text.strip())
        if not options.minimum <= len(unique) <= options.maximum:
            raise ValueError("Число уникальных понятий вне заданного диапазона")
        return list(unique.values())

    def publish(self, store, unit, values):
        return store.concepts(unit, values)


class Summaries:
    label = "Резюме"
    instruction = "Составь одно точное резюме целевого узла и предоставленной ветки. Укажи существенные условия, участников, исключения и последствия, если они есть. Не добавляй сведений из контекста."
    schema = '{"summary":"текст"}'

    def constraint(self, options):
        return f"От {options.short} до {options.long} слов."

    def validate(self, result, options):
        text = result.get("summary")
        if not isinstance(text, str) or not options.short <= len(text.split()) <= options.long:
            raise ValueError("Ожидается строка summary заданной длины")
        return [" ".join(text.split())]

    def publish(self, store, unit, values):
        return store.summary(unit, values[0])


METHODS = {"concepts": Concepts(), "summaries": Summaries()}
