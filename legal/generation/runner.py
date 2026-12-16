import json
import logging
from time import perf_counter

from ..adapters import ServiceError
from ..jobs.context import with_limits
from ..values import now
from .methods import METHODS
from .options import Options
from .prompts import generate
from .queue import Queue
from .storage import publish


def execute(index, ai, row):
    cfg = json.loads(row["config"])
    with with_limits(cfg["limits"]):
        return process(index, ai, row, cfg)


def process(index, ai, row, cfg):
    if cfg["space"] != ai.space or cfg["model"] != ai.model:
        raise ValueError("Модель изменилась с момента запуска")
    opt = Options.parse(cfg["options"])
    unit = json.loads(row["unit"])
    kind = unit["kind"]
    prompt = cfg["prompts"][kind]
    values = None
    if opt.mode != "embed":
        for attempt in range(opt.retries + 1):
            try:
                values = generate(ai, unit, prompt, opt)
                break
            except (ValueError, ServiceError):
                if attempt == opt.retries:
                    raise
    meta = dict(
        token=cfg["uuid"] + ":" + str(row["id"]),
        job=row["job"],
        hash=unit["hash"],
        version=prompt["id"],
        generated=now(),
        model=ai.model,
        space=ai.space,
        ids=unit["ids"],
        parents=unit["parents"],
    )
    return publish(index, METHODS[kind], unit, values, meta)


def step(db, corpus, ai):
    queue = Queue(db)
    row = queue.claim()
    if not row:
        return False
    start = perf_counter()
    try:
        result = execute(corpus.index, ai, row)
    except Exception as exc:
        logging.warning("Generation item %s failed: %s", row["id"], type(exc).__name__)
        error = (
            str(exc)[:300] if isinstance(exc, (ValueError, ServiceError)) else type(exc).__name__
        )
        queue.finish(row, perf_counter() - start, error=error or "Ошибка генерации")
    else:
        queue.finish(row, perf_counter() - start, result=result)
    return True
