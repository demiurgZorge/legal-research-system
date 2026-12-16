from collections import defaultdict

from ..jobs.context import checkpoint


def expand(catalog, seeds, used, codes, model, settings):
    frontier = list(seeds)[: settings["width"]]
    seen = set(seeds)
    found = {}
    for depth in range(1, settings["depth"] + 1):
        if not frontier:
            break
        checkpoint()
        links = defaultdict(list)
        for row in catalog.concepts(frontier, model):
            if row["id"] in used or row["code"] not in codes:
                continue
            used.add(row["id"])
            origin = next((i for i in frontier if i in row["article_ids"]), None)
            if not origin:
                continue
            for target in set(row["article_ids"]) - seen:
                if target.partition(":")[0] in codes:
                    links[target].append(f"{origin} → {row['concept']}")
        frontier = sorted(links, key=lambda x: (-len(links[x]), x))[: settings["width"]]
        seen.update(frontier)
        for target in frontier:
            found[target] = dict(depth=depth, via=links[target][:5], links=len(links[target]))
    return found


def combine(groups, settings):
    scores = defaultdict(float)
    for key, items in groups.items():
        weight = settings["weight_" + key]
        if weight:
            for rank, article in enumerate(items, 1):
                scores[article] += weight / (60 + rank)
    return sorted(scores, key=lambda x: (-scores[x], x))


def evaluate(items, question, k):
    required = set(question["required"])
    relevant = required.union(question["optional"])
    top = set(items[:k])
    return dict(
        recall=len(top & required) / len(required) if required else None,
        precision=len(top & relevant) / len(top) if top and required else None,
        missing=sorted(required - top),
        errors=sorted(top.intersection(question["excluded"])),
        unmarked=len(top - relevant - set(question["excluded"])),
        positions={
            key: items.index(key) + 1 if key in items else None for key in question["required"]
        },
    )
