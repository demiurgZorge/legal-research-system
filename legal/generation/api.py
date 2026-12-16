import uuid

from ..jobs.context import with_limits
from ..jobs.limits import Settings
from ..pipeline import Csv
from .graph import GraphSnapshot
from .library import remove, selection
from .methods import METHODS
from .options import Options
from .planner import build
from .prompts import VARIABLES, Prompts, generate
from .queue import Queue
from .storage import initialize


class GenerationAPI:
    def __init__(self, store, corpus, ai, writable):
        self.db = store.db
        self.corpus, self.ai, self.writable = corpus, ai, writable
        self.queue = Queue(self.db)
        self.prompts = Prompts(self.db)

    def handle(self, path, data):
        command = path.removeprefix("/generation/")
        if command == "info":
            return dict(
                prompts=self.prompts.versions(),
                variables=sorted(VARIABLES),
                methods={k: dict(label=m.label, schema=m.schema) for k, m in METHODS.items()},
                model=self.ai.model,
                space=self.ai.space,
                writable=self.writable,
            )
        if command == "save":
            return dict(id=self.prompts.save(data))
        if command == "jobs":
            return self.queue.listing()
        if command == "log":
            return self.queue.log(data["id"], data.get("offset", 0), data.get("errors", False))
        if command == "control" and data["action"] in ("pause", "stop"):
            return self.queue.control(data["id"], data["action"])
        if not self.corpus:
            raise ValueError("Подключите корпус")
        index = self.corpus.index
        if command in ("list", "export"):
            with index.connect() as db:
                plan = selection(db, data)
                if command == "export":
                    return self.export(db, plan, data["kind"])
                start = max(0, data.get("offset", 0))
                plan["rows"] = plan["rows"][start : start + 100]
                return plan
        if command == "source":
            opt = Options.parse(
                dict(code=data["code"], root=data["node"], level="self", kind="summaries")
            )
            graph = GraphSnapshot(self.corpus, opt.code)
            unit = graph.unit(next(graph.roots(opt)), opt.kind, opt)
            if not unit:
                raise ValueError("Нет текста для выбранного узла")
            return dict(title=unit["title"], text=unit["text"])
        if command == "test":
            opt = Options.parse(data["options"])
            if opt.kind not in METHODS:
                raise ValueError("Испытайте один метод")
            graph = GraphSnapshot(self.corpus, opt.code)
            current = self.prompts.freeze(opt)[opt.kind]
            limits = Settings(self.db, self.ai).values()
            answers = []
            for root in graph.roots(opt):
                unit = graph.unit(root, opt.kind, opt)
                if not unit:
                    continue
                with with_limits(limits):
                    pair = [generate(self.ai, unit, p, opt) for p in (current, data["prompt"])]
                answers.append(dict(unit=unit, old=pair[0], new=pair[1]))
                if len(answers) >= min(20, max(1, data.get("count", 1))):
                    break
            if not answers:
                raise ValueError("Нет текста по выбранным условиям")
            return answers
        if command == "plan":
            return self.plan(data, False)
        if not self.writable:
            raise ValueError("Запись отключена · corpus.allow_import = false")
        if command == "start":
            return self.plan(data, True)
        if command == "control":
            return self.queue.control(data["id"], data["action"])
        if command == "delete":
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                if self.queue.active(data["code"]):
                    raise ValueError("Сначала остановите обработку кодекса")
                return remove(index, data)
        raise ValueError("Неизвестная операция индексации")

    def plan(self, data, start):
        opt = Options.parse(data["options"])
        prompts = self.prompts.freeze(opt)
        plan, items = build(self.corpus, opt, prompts)
        if not start:
            avg = self.db.execute(
                """SELECT avg(i.seconds) FROM gen_items i JOIN gen_jobs j ON i.job=j.id
                WHERE i.status='done' AND json_extract(j.config,'$.options.kind')=? AND json_extract(j.config,'$.model')=?""",
                (opt.kind, self.ai.model),
            ).fetchone()[0]
            return dict(plan, seconds=round(avg * len(items)) if avg else None)
        if not items or data.get("token") != plan["token"]:
            raise ValueError("Пересчитайте план перед запуском")
        with self.corpus.index.connect(write=True) as db:
            initialize(db, opt.code)
        config = dict(
            options=opt.model_dump(),
            prompts=prompts,
            model=self.ai.model,
            space=self.ai.space,
            limits=Settings(self.db, self.ai).values(),
            uuid=uuid.uuid4().hex,
        )
        return self.queue.start(config, items, plan["token"])

    def export(self, db, plan, kind):
        if kind == "concepts":
            rows = [dict(node_id=r["node"], concept=r["text"]) for r in plan["rows"]]
        else:
            rows = db.execute(
                """SELECT id AS summary_id,source_id,article_id,article_title,point_id,point_label,
                summary,context_node_ids::text,context_text,source_node_ids::text,source_text
                FROM legal_normative_summary_embeddings WHERE id=ANY(%s) ORDER BY point_id""",
                ([r["id"] for r in plan["rows"]],),
            ).fetchall()
        return dict(csv=Csv.dump(kind, rows))
