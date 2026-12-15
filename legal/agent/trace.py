from functools import wraps
from time import perf_counter

from ..context.monitor import local_step
from ..jobs.context import checkpoint
from .activity import LABELS, NAMES


def traced(stage, node):
    @wraps(node)
    def invoke(state):
        details = {}
        if stage == "assistant":
            details["round"] = state["steps"] + 1
        checkpoint(NAMES[stage], **details)
        started = perf_counter()
        result = node(state)
        events = result.pop("_events", [])
        if stage == "retrieve":
            checkpoint(NAMES[stage], candidates=len(result["candidates"]))
        elif stage in ("read", "tools"):
            rows = result["evidence"]
            checkpoint(
                NAMES[stage],
                count=len(rows),
                sources=[r.get("title") or r["point"] for r in rows[-3:]],
                actions=[LABELS.get(e["tool"], e["tool"]) for e in events[:12]],
            )
        else:
            checkpoint()
        if stage in ("retrieve", "read", "tools"):
            local_step(NAMES[stage], dict(round=state["steps"]), dict(events=events))
        elapsed = round((perf_counter() - started) * 1000)
        event = dict(stage=stage, ms=elapsed, events=events)
        return dict(result, trace=[*state["trace"], event])

    return invoke
