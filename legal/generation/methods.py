"""Каждая методика определяет контракт ответа и адаптер записи."""

from ..values import encode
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


class SummaryError(ValueError):
    """Причина для повторного запроса и отдельный фрагмент ответа для журнала."""

    def __init__(self, reason, result):
        super().__init__(reason)
        raw = encode(result)
        self.preview = raw[:1500] + ("…" if len(raw) > 1500 else "")


class Summaries:
    label = "Резюме"
    instruction = "Составь одно точное резюме целевого узла и предоставленной ветки. Укажи существенные условия, участников, исключения и последствия, если они есть. Не добавляй сведений из контекста."
    schema = '{"summary":"текст"}'

    def constraint(self, options):
        return (
            f"Поле summary должно содержать одну строку от {options.short} до "
            f"{options.long} слов включительно. Считай слова по пробелам. "
            "Проверь длину перед ответом. При необходимости переформулируй текст."
        )

    def validate(self, result, options):
        if "summary" not in result:
            raise SummaryError("В ответе отсутствует поле summary.", result)
        text = result["summary"]
        if not isinstance(text, str):
            kind = {
                list: "массив", dict: "объект", type(None): "null", bool: "логическое значение"
            }.get(type(text), "число")
            raise SummaryError(f"В поле summary получен {kind}. Нужна строка.", result)
        words = text.split()
        count = len(words)
        if not count:
            raise SummaryError("Поле summary пустое. Заполни его по исходному тексту.", result)
        if not options.short <= count <= options.long:
            correction = (
                "Сократи формулировку, сохрани существенные условия."
                if count > options.long
                else "Добавь существенные детали из исходного текста."
            )
            raise SummaryError(
                f"Длина summary · {count} слов. Допустимо от {options.short} до "
                f"{options.long}. {correction}", result
            )
        return [" ".join(words)]

    def publish(self, store, unit, values):
        return store.summary(unit, values[0])


METHODS = {"concepts": Concepts(), "summaries": Summaries()}
