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
            if e["article"].startswith("case:")
            else [i, e["point"], e["original"]]
            for i, e in enumerate(evidence, 1)
        ]
        payload = dict(
            **state["request"], fragments=fragments, research_note=state["note"], stop=state["stop"]
        )
        answer = self.ai.json(ANSWER, payload)
        claims = list(verified_claims(answer, len(fragments)))
        return dict(
            claims=claims,
            unknowns=answer.get("unknowns", []),
            status="draft" if claims else "no_supported_claims",
            _events=[dict(input=payload, output=answer)],
        )
