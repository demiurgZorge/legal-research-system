from ...context.manager import ContextManager
from ..prompts import FACTS


class Prepare:
    def __init__(self, ai):
        self.ai = ai

    def __call__(self, state):
        request = state["request"]
        result, packed = ContextManager(self.ai).json("Разбор вопроса", FACTS, request)
        terms = result.get("terms", [])
        phrases = (
            [t.strip() for t in terms if isinstance(t, str) and t.strip()]
            if isinstance(terms, list)
            else []
        )
        queries = list(dict.fromkeys([request["question"], *phrases[:3]]))
        return dict(queries=queries, facts=result, _events=[dict(input=packed.data, output=result)])
