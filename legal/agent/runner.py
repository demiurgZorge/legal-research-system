from ..corpus import scope
from ..documents.navigation import preview
from ..drafts.batch import DraftBatch
from ..jobs.context import limit as setting
from .graph import build_graph
from .nodes.blank import blank_filename
from .specialists.commands import direct


class ResearchAgent:
    def __init__(self, archive, ai, external=None):
        self.store, self.ai = archive, ai
        limit = getattr(ai, "max_rounds", 8)
        self.limit = setting("rounds", limit if type(limit) is int else 8)
        self.graph = build_graph(archive, ai, external, self.limit)

    def ask(self, question, dialog="default", code=None):
        if not question.strip():
            raise ValueError("Пустой вопрос")
        filename = blank_filename(question)
        special = direct(question, code) if not filename else None
        local = bool(filename or special)
        history = (
            []
            if local
            else [
                [r["question"], r["claims"]] for r in self.store.history(dialog, setting("history"))
            ]
        )
        outline = {"files": []} if local else self.store.documents.outline(dialog)
        state = self.graph.invoke(
            dict(
                request=dict(question=question, history=history),
                dialog=dialog,
                batch=DraftBatch(),
                blank_filename=filename,
                special=special,
                materials=preview(
                    outline, size=setting("documents"), chars=setting("summary_chars")
                )
                if outline["files"]
                else {},
                code=code,
                scope=scope(code),
                steps=0,
                seen=[],
                messages=[],
                trace=[],
                stop="",
                note="",
            ),
            config={"recursion_limit": 2 * self.limit + 10},
        )
        keys = (
            "queries",
            "candidates",
            "selected",
            "evidence",
            "claims",
            "unknowns",
            "status",
            "code",
            "steps",
            "stop",
            "facts",
            "trace",
        )
        report = {k: state[k] for k in keys}
        if special:
            report["special_result"] = state["special_result"]
        report.update(
            max_rounds=self.limit, question=question, model=self.ai.model, space=self.ai.space
        )
        batch = state["batch"]
        if batch.items:
            report["drafts"] = batch.metadata()
        report["id"] = self.store.record(dialog, report, batch.items)
        return report


def investigate(archive, ai, question, dialog="default", external=None, code=None):
    return ResearchAgent(archive, ai, external).ask(question, dialog, code)
