from .documents.api import CaseAPI
from .sources import SOURCES
from .pipeline import Csv, Extract, IndexWriter, prepare
from .agent.runner import ResearchAgent
from .agent.activity import for_browser


class Service:
    def __init__(self, store, ai, corpus, allow_import=False):
        self.store = store
        self.ai = ai
        self.corpus = corpus
        self.allow_import = allow_import

    def handle(self, path, data):
        dialog = data.get("dialog", "default")
        if path.startswith("/practice/"):
            from .practice.api import handle

            return handle(self.corpus, self.allow_import, path, data)
        if path == "/drafts/download":
            return self.store.drafts.download(dialog, data["id"])
        if path.startswith("/case/"):
            return CaseAPI(self.store.documents, self.ai).handle(path, dialog, data)
        if path == "/info":
            profile = getattr(self.ai, "practice", None)
            return dict(
                sources={k: v.name for k, v in SOURCES.items()},
                practice_model=profile.get("model") if isinstance(profile, dict) and profile.get("base_url") else None,
                connected=self.corpus is not None,
                writable=self.allow_import,
            )
        if path == "/check-embedding":
            vector = self.ai.vector("ставка рефинансирования")
            return dict(dimension=len(vector))
        if path == "/ask":
            return for_browser(
                ResearchAgent(self.store, self.ai, self.corpus).ask(
                    data["question"], dialog, data.get("code")
                )
            )
        if path == "/history":
            return [for_browser(report) for report in self.store.history(dialog)]
        if path == "/study":
            return {"study": self.store.study(data, self.ai)}
        if path == "/preview":
            rows = Csv.load(data["kind"], data["csv"])
            return dict(rows=len(rows), unique=len(prepare(data["kind"], rows)), sample=rows[:3])
        if not self.corpus:
            raise ValueError("Включите corpus.enabled в config.toml и перезапустите сервер")
        if path == "/titles":
            return self.corpus.nav.titles(data["ids"])
        if path == "/tool":
            return self.corpus.call(data["tool"], data["args"])
        if path == "/extract":
            groups = Extract(self.ai, self.corpus).generate(data["node_id"])
            files = {k: Csv.dump(k, rows) for k, rows in groups.items()}
            return dict(files=files, rows=groups) if data.get("preview") else files
        if path == "/import":
            if not self.allow_import:
                raise ValueError("Запись отключена. Проверьте corpus.allow_import")
            kind = data["kind"]
            return dict(
                processed=IndexWriter(self.corpus.index).write(kind, Csv.load(kind, data["csv"]))
            )
        raise ValueError("Неизвестная команда")
