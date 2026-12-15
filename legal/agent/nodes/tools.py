import json
import logging
from time import perf_counter

from pydantic import ValidationError

from ...jobs.context import Cancelled, checkpoint, limit
from ...values import digest, encode
from ..activity import LABELS
from ..protocol import tool_message
from ..tools.catalog import DRAFTS, catalog
from ..tools.dispatch import Dispatcher
from ..tools.evidence import merge

LOG = logging.getLogger(__name__)


class Tools:
    def __init__(self, store, ai, corpus, limit):
        self.dispatch = Dispatcher(store, ai, corpus)
        self.corpus, self.limit = corpus, limit

    def execute(self, call, state, allowed, seen):
        name = call["name"]
        # Повтор невалидного вызова тоже должен завершать зацикливание.
        try:
            raw = json.loads(call["arguments"])
            key = json.dumps(raw, sort_keys=True)
        except ValueError:
            key = call["arguments"]
        attempt = digest([name, key])
        if attempt in seen:
            return {
                "status": "repeated",
                "message": "Измените аргументы или завершите проверку",
            }, []
        seen.add(attempt)
        if name not in allowed:
            return {"status": "unknown_tool"}, []
        try:
            model = allowed[name].args.model_validate_json(call["arguments"])
            args = model.model_dump(mode="json")
            signature = digest(["validated", name, json.dumps(args, sort_keys=True)])
            if signature in seen:
                return {
                    "status": "repeated",
                    "message": "Измените запрос или завершите проверку",
                }, []
            if name in DRAFTS:
                response = state["batch"].create(name, model)
                if response["status"] == "ok":
                    seen.add(signature)
                return response, []
            seen.add(signature)
            return self.dispatch.execute(name, args, state)
        except ValidationError as exc:
            if name in DRAFTS:
                return dict(
                    status="invalid_arguments",
                    errors=[dict(field=e["loc"], reason=e["msg"]) for e in exc.errors()[:5]],
                ), []
            return {"status": "invalid_arguments", "fields": [e["loc"] for e in exc.errors()]}, []
        except ValueError as exc:
            if name in DRAFTS:
                return dict(status="draft_error", message=str(exc)[:200]), []
            return {"status": "invalid_scope_or_value"}, []
        except Cancelled:
            raise
        except Exception as exc:
            LOG.warning("Tool %s failed (%s)", name, type(exc).__name__)
            return {"status": "error", "error": type(exc).__name__}, []

    def __call__(self, state):
        allowed = catalog(self.corpus, state["scope"], state.get("materials"))
        seen, events, responses = set(state["seen"]), [], []
        sources = state["evidence"]
        for i, call in enumerate(state["pending"]):
            start = perf_counter()
            fn = call["function"]
            checkpoint("Инструменты", tool=LABELS.get(fn["name"], "Проверка вызова"))
            if i >= limit("calls"):
                result, additions = {"status": "batch_limit"}, []
            else:
                result, additions = self.execute(fn, state, allowed, seen)
            sources = merge(sources, additions)
            status = result.get("status", "ok") if isinstance(result, dict) else "ok"
            events.append(
                dict(
                    tool=fn["name"],
                    arguments=fn["arguments"],
                    output=result,
                    status=status,
                    ms=round((perf_counter() - start) * 1000),
                )
            )
            body = encode(result)
            if len(body) > limit('tool_chars'):
                result = dict(truncated=True, excerpt=body[:limit('tool_chars')-60])
            responses.append(tool_message(call["id"], result))
        stop = ""
        if all(e["status"] in ("repeated", "batch_limit") for e in events):
            stop = "repeated"
        elif state["steps"] >= self.limit:
            stop = "limit"
        return dict(
            evidence=sources,
            seen=sorted(seen),
            pending=[],
            stop=stop,
            messages=[*state["messages"], *responses],
            _events=events,
        )
