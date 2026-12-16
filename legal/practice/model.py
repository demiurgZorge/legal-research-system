"""Изолированный запрос к профилю llm5, без изменения настроек диалога."""

import json
import re
from ..adapters import ServiceError
from ..values import encode


def complete(ai, system, data):
    profile = ai.practice
    base = profile.get("base_url", "").rstrip("/")
    model = profile.get("model")
    if not base or not model:
        raise ValueError(
            "Задайте base_url и model в [llm5] файла config.toml и перезапустите сервер"
        )
    url = base if base.endswith("/chat/completions") else base + "/chat/completions"
    result = ai.post(
        url,
        dict(
            model=model,
            temperature=0,
            max_tokens=4096,
            messages=[
                dict(role="system", content=system),
                dict(role="user", content=encode(data)),
            ],
        ),
        "Судебная практика · llm5",
        int(profile.get("timeout", 1800)),
    )
    try:
        choice = result["choices"][0]
        if choice.get("finish_reason") == "length":
            raise ValueError(
                "Ответ обрезан. Дай меньше позиций и сократи формулировки."
            )
        text = choice["message"]["content"].strip()
    except (IndexError, KeyError, TypeError, AttributeError) as exc:
        raise ServiceError("llm5 · нет текста ответа модели") from exc
    text = re.sub(r"^<think>.*?</think>", "", text, flags=re.S).strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I)
    return json.loads(text)
