def preview(outline, offset=0, size=6, chars=300):
    files = outline["files"]
    return dict(
        summary=outline["summary"],
        total=len(files),
        documents=[
            dict(
                document_id=f["id"],
                name=f["name"],
                parts=f["total"],
                summary=(f["summary"] or "")[:chars],
            )
            for f in files[offset : offset + size]
        ],
    )


class Navigation:
    def __init__(self, repo):
        self.repo = repo

    def execute(self, name, args, case):
        if name == "list_documents":
            return preview(self.repo.outline(case), args["offset"]), []
        if name == "get_document_summary":
            for file in self.repo.files(case):
                if file["id"] == args["document_id"]:
                    return file, []
            return dict(status="NOT_FOUND"), []
        parts = self.repo.parts(case, **args, limit=3)
        sources = []
        if name == "read_document":
            for part in parts:
                article = f"case:{part['document_id']}"
                sources.append(
                    dict(
                        article=article,
                        point=f"{article}:{part['num']}",
                        title=f"{part['name']} · {part['label']}",
                        original=part["body"],
                    )
                )
        return dict(status="ok" if parts else "NOT_FOUND", parts=parts), sources
