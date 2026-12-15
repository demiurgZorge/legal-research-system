from ...context.manager import ContextManager
from ...jobs.context import limit
from ...values import numbers
from ..prompts import selection_prompt
from ..tools.evidence import merge, read_source


class Overview:
    def __init__(self, ai):
        self.ai = ai

    def __call__(self, state):
        pool = state["candidates"]
        if not pool:
            return dict(selected=[])
        menu = [
            [i, h["article"], h["title"], h["summary"] or h["description"]]
            for i, h in enumerate(pool, 1)
        ]
        payload = dict(**state["request"], menu=menu)
        size = limit("reading")
        result, packed = ContextManager(self.ai).json(
            "Обзор статей", selection_prompt(size), payload
        )
        chosen = numbers(result.get("numbers", []), len(packed.data["menu"]))[:size]
        return dict(
            selected=[pool[i - 1]["article"] for i in chosen],
            _events=[dict(input=packed.data, output=result)],
        )


class InitialReading:
    def __init__(self, store, corpus):
        self.store, self.corpus = store, corpus

    def __call__(self, state):
        sources, events = [], []
        pool = {h["article"]: h for h in state["candidates"]}
        for key in state["selected"]:
            rows = read_source(self.store, self.corpus, key, pool[key].get("external"))
            sources = merge(sources, rows)
            events.append(
                dict(tool="get_text", args={"node_id": key}, status="ok" if rows else "NOT_FOUND")
            )
        return dict(evidence=sources, _events=events)
