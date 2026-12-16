from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from ..sources import get_source
from .methods import METHODS


class Options(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    code: str
    root: str = ""
    level: Literal["self", "art", "p", "a", "ch", "sec", "subsec", "sp"] = "art"
    kind: str = "both"
    first: str = ""
    last: str = ""
    depth: int = Field(default=-1, ge=-1, le=100)
    parents: bool = True
    children: bool = True
    mode: Literal["missing", "all", "changed", "version", "embed"] = "missing"
    minimum: int = Field(default=0, ge=0, le=150)
    maximum: int = Field(default=15, ge=1, le=150)
    short: int = Field(default=1, ge=1, le=2000)
    long: int = Field(default=40, ge=1, le=2000)
    retries: int = Field(default=1, ge=0, le=3)
    versions: dict[str, int] = {}

    @property
    def kinds(self):
        return list(METHODS) if self.kind == "both" else [self.kind]

    @classmethod
    def parse(cls, raw):
        try:
            obj = cls.model_validate(raw)
        except ValidationError as exc:
            raise ValueError(
                "Проверьте параметры генерации · " + str(exc.errors()[0]["loc"])
            ) from exc
        get_source(obj.code)
        if obj.kind != "both" and obj.kind not in METHODS:
            raise ValueError("Неизвестный метод")
        if obj.minimum > obj.maximum or obj.short > obj.long:
            raise ValueError("Минимум превышает максимум")
        if obj.level == "self" and not obj.root:
            raise ValueError("Укажите ID узла")
        if obj.root and not obj.root.startswith(obj.code + ":"):
            raise ValueError("Узел из другого кодекса")
        return obj
