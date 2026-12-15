from functools import wraps
from time import perf_counter


def traced(stage, node):
    @wraps(node)
    def invoke(state):
        started = perf_counter()
        result = node(state)
        events = result.pop("_events", [])
        elapsed = round((perf_counter() - started) * 1000)
        event = dict(stage=stage, ms=elapsed, events=events)
        return dict(result, trace=[*state["trace"], event])

    return invoke
