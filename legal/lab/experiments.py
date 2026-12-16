from statistics import mean

from ..adapters import ServiceError
from ..jobs.context import Cancelled, checkpoint, committing
from .search import Comparison


def aggregate(results):
    data = {}
    for key in ("title", "concept", "summary", "related", "combined", "review"):
        rows = [r["metrics"][key] for r in results if key in r.get("metrics", {})]
        if not rows:
            continue
        data[key] = {"count": len(rows)}
        for name in ("precision", "recall"):
            values = [r[name] for r in rows if r[name] is not None]
            data[key][name] = mean(values) if values else None
    return data


def experiment(corpus, ai, plan):
    if not corpus:
        raise ValueError("Подключите корпус кодексов")
    search = Comparison(corpus, ai, plan["settings"])
    results = []
    for i, item in enumerate(plan["questions"], 1):
        checkpoint(f"Сравнение · {i} из {len(plan['questions'])}")
        try:
            results.append(search.run(item))
        except Cancelled:
            raise
        except Exception as exc:
            reason = (
                str(exc)[:200]
                if isinstance(exc, (ValueError, ServiceError))
                else type(exc).__name__
            )
            results.append(dict(question=item, error=reason))
    committing()
    return dict(
        settings=plan["settings"],
        model=ai.model,
        space=ai.space,
        results=results,
        averages=aggregate(results),
    )
