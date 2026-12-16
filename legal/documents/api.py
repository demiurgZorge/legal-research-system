from .importer import Importer
from .research import Research


class CaseAPI:
    def __init__(self, repo, ai):
        self.repo = repo
        self.importer = Importer(repo, getattr(ai, "recognize_image", None))
        self.research = Research(repo, ai)

    def handle(self, path, case, data):
        if not isinstance(case, str) or not case.strip():
            raise ValueError("Укажите дело")
        doc = data.get("document_id")
        if path == "/case/upload":
            return self.importer.save(case, data["name"], data["content"])
        if path == "/case/study":
            self.research.document(case, doc)
        elif path == "/case/brief":
            self.research.case(case)
        elif path == "/case/read":
            return self.repo.parts(
                case,
                doc,
                start=max(1, int(data.get("start", 1))),
                query=data.get("query", "").strip(),
                offset=max(0, int(data.get("offset", 0))),
                limit=21,
            )
        elif path != "/case/list":
            raise ValueError("Неизвестная операция")
        return self.repo.outline(case)
