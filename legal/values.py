import hashlib
import json
import math
from datetime import datetime, timezone


def encode(value):
    return json.dumps(value, ensure_ascii=False, allow_nan=False)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def cosine(a, b):
    if not a or len(a) != len(b):
        raise ValueError("Несовместимая размерность векторов")
    scale = math.hypot(*a) * math.hypot(*b)
    if not scale or not math.isfinite(scale):
        raise ValueError("Некорректный вектор")
    return sum(x * y for x, y in zip(a, b)) / scale


def now():
    return datetime.now(timezone.utc).isoformat()


def numbers(values, size):
    if not isinstance(values, list):
        raise ValueError("Ожидался массив номеров")
    return list(dict.fromkeys(i for i in values if type(i) is int and 1 <= i <= size))
