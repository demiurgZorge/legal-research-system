from ..values import digest
from .graph import GraphSnapshot
from .library import records, states
from .storage import ready


def eligible(mode, unit, existing, meta, prompt):
    if mode == "all":
        return True
    if mode == "embed":
        return existing
    if mode == "missing":
        return not existing and not meta
    if mode == "changed":
        return not meta or unit["hash"] != meta.get("hash")
    return not meta or meta.get("version") != prompt["id"]


def build(corpus, options, prompts):
    graph = GraphSnapshot(corpus, options.code)
    roots = list(graph.roots(options))
    items = []
    skipped = empty = existing = 0
    with corpus.index.connect() as db:
        for kind in options.kinds:
            origins = states(db, options.code, kind) if ready(db, options.code) else {}
            indexed = {r["node"] for r in records(db, options.code, kind, origins)}
            for r in roots:
                unit = graph.unit(r, kind, options)
                if not unit:
                    empty += 1
                    continue
                node = unit["node"]
                if not eligible(
                    options.mode, unit, node in indexed, origins.get(node), prompts[kind]
                ):
                    skipped += 1
                    continue
                existing += int(node in indexed)
                items.append(unit)
    plan = dict(
        roots=len(roots),
        total=len(items),
        skipped=skipped,
        empty=empty,
        chars=sum(len(i["text"]) for i in items),
        calls=0 if options.mode == "embed" else len(items),
        existing=existing,
    )
    plan["token"] = digest(
        [options.model_dump(), prompts, plan, [(x["node"], x["kind"], x["hash"]) for x in items]]
    )
    return plan, items
