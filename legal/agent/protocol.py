"""OpenAI-совместимый обмен с локальным сервером. Сохраняем пары вызов–результат."""

from ..values import encode


def assistant_message(raw, step):
    calls = []
    used = set()
    for i, item in enumerate(raw.get("tool_calls") or []):
        function = item.get("function") or {}
        args = function.get("arguments", "{}")
        ident = item.get("id")
        if not isinstance(ident, str) or not ident or ident in used:
            ident = f"call_{step}_{i}"
        used.add(ident)
        calls.append(
            dict(
                id=ident,
                type="function",
                function=dict(
                    name=function.get("name", ""),
                    arguments=args if isinstance(args, str) else encode(args),
                ),
            )
        )
    message = dict(role="assistant", content=raw.get("content") or "")
    if calls:
        message["tool_calls"] = calls
    return message


def tool_message(ident, result):
    return dict(role="tool", tool_call_id=ident, content=encode(result))


def compact(messages, limit):
    """Передаём целые пары. Системное сообщение и последняя группа остаются."""
    groups = []
    for msg in messages[2:]:
        if msg["role"] == "assistant":
            groups.append([])
        groups[-1].append(msg)
    while len(groups) > 1 and len(encode(groups)) > limit:
        groups.pop(0)
    return messages[:2] + [m for group in groups for m in group]
