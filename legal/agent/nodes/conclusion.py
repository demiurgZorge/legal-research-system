from ...context.manager import ContextManager
from ...values import numbers
from ..prompts import ANSWER


def verified_claims(answer, size):
    for claim in answer.get("claims", []):
        if not isinstance(claim, dict):
            continue
        ids = claim.get("sources")
        if not isinstance(ids, list):
            continue
        valid = numbers(ids, size)
        text = claim.get("text")
        if valid and len(valid) == len(ids) and isinstance(text, str) and text.strip():
            yield dict(text=text, sources=valid)


class Conclusion:
    def __init__(self, ai):
        self.ai = ai

    def __call__(self, state):
        evidence = state["evidence"]
        if not evidence:
            if state.get("batch") and state["batch"].items:
                return dict(
                    status="draft_files", claims=[], unknowns=state["facts"].get("unknowns", [])
                )
            status = "no_evidence" if state["candidates"] else "no_candidates"
            return dict(status=status, claims=[], unknowns=state["facts"].get("unknowns", []))
        fragments = [
            [i, e["point"], e["title"], e["original"]]
            if e["article"].startswith(("case:", "practice:"))
            else [i, e["point"], e["original"]]
            for i, e in enumerate(evidence, 1)
        ]
        payload = dict(
            **state["request"], fragments=fragments, research_note=state["note"], stop=state["stop"]
        )
        instruction = ANSWER
        if any(e.get("practice") for e in evidence):
            from ...practice.agent import CONCLUSION as practice_rules

            instruction += practice_rules
        answer, packed = ContextManager(self.ai).json("Заключение", instruction, payload)
        claims = list(verified_claims(answer, len(packed.data["fragments"])))
        unknowns = answer.get("unknowns") or []
        unknowns = list(unknowns) if isinstance(unknowns, list) else [str(unknowns)]
        if packed.cuts:
            unknowns.append("Контекст заключения сокращён. " + " · ".join(packed.cuts))
        return dict(
            claims=claims,
            unknowns=unknowns,
            status="draft" if claims else "no_supported_claims",
            _events=[dict(input=packed.data, output=answer)],
        )
