from ..jobs.context import limit
from collections import Counter


def rank(groups):
    votes = Counter()
    best = {}
    for hits in groups:
        for kind in ("summary", "concept", "title"):
            seen = set()
            for hit in sorted(hits, key=lambda h: (-h["score"], h["article"], h["point"])):
                key = hit["article"]
                if hit["kind"] != kind or key in seen:
                    continue
                seen.add(key)
                votes[key] += 1 / (60 + len(seen))
                if key not in best or (kind == "summary", hit["score"]) > (
                    best[key]["kind"] == "summary",
                    best[key]["score"],
                ):
                    best[key] = hit
    return [best[k] for k, _ in votes.most_common(limit("candidates"))]
