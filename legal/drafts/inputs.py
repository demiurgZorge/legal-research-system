"""Структурированные аргументы инструментов. Модель не задаёт пути или формулы."""

from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class DraftInput(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class TextDraft(DraftInput):
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(
        min_length=1,
        max_length=60000,
        description="Текст с абзацами через перенос строки. Для подзаголовков используй ## в начале строки.",
    )


class PlainTextDraft(DraftInput):
    model_config = ConfigDict(str_strip_whitespace=False)
    title: str = Field(min_length=1, max_length=160, pattern=r"\S")
    body: str = Field(
        min_length=1,
        max_length=60000,
        pattern=r"\S",
        description="Точное содержимое TXT без разметки. Заголовок автоматически не добавляется.",
    )


class PdfDraft(DraftInput):
    title: str = Field(min_length=1, max_length=160)
    body: str = Field(
        default="",
        max_length=60000,
        description="Текст с абзацами. Оставь пустым для копии Word с тем же title в текущем ответе.",
    )


class Charge(DraftInput):
    basis: str = Field(
        min_length=1,
        max_length=250,
        description="Обязательство и основание, например пункт договора",
    )
    kind: Literal["daily", "annual", "percent", "fixed"]
    amount: float = Field(gt=0, le=999999999999, description="База или сумма фиксированного штрафа")
    rate: float = Field(default=0, ge=0, le=10000, description="Процент, например 0.1 для 0,1%")
    start: date | None = Field(default=None, description="Начальная дата начисления YYYY-MM-DD")
    end: date | None = Field(
        default=None, description="Последний день начисления включительно YYYY-MM-DD"
    )
    year_days: Literal[360, 365, 366] | None = None

    @model_validator(mode="after")
    def check(self):
        period = self.kind in ("daily", "annual")
        if period:
            if not self.start or not self.end or self.start > self.end or self.start.year < 1901:
                raise ValueError("Укажите упорядоченные даты начисления с 1901 года")
        elif self.start or self.end:
            raise ValueError("Для разового штрафа даты не нужны")
        if (self.kind == "annual") != (self.year_days is not None):
            raise ValueError("Укажите year_days только для годовой ставки")
        if (self.kind == "fixed") != (self.rate == 0):
            raise ValueError("Для fixed ставка равна 0, иначе укажите положительную ставку")
        if Decimal(str(self.amount)).as_tuple().exponent < -2:
            raise ValueError("Денежная сумма должна иметь не более двух знаков после запятой")
        if self.total > Decimal("9999999999999"):
            raise ValueError("Слишком большая сумма для точности Excel")
        return self

    @property
    def days(self):
        return (self.end - self.start).days + 1 if self.start else 1

    @property
    def total(self):
        value = Decimal(str(self.amount))
        if self.kind != "fixed":
            value = value * Decimal(str(self.rate)) * self.days / 100 / (self.year_days or 1)
        return value.quantize(Decimal(".01"), rounding=ROUND_HALF_UP)


class Calculation(DraftInput):
    title: str = Field(min_length=1, max_length=160)
    currency: str = Field(
        pattern="^[A-Z]{3}$", description="Код валюты, указанный в материалах или вопросе"
    )
    rows: list[Charge] = Field(
        min_length=1,
        max_length=300,
        description="daily — за день, annual — годовая с year_days, percent — разовый %, fixed — сумма. Периоды указывай включительно.",
    )
