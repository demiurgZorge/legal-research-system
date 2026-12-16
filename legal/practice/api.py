from pathlib import Path

from ..sources import get_source
from .repository import Library
from .schema import Document, parse
from .search import read, search

ROOT = Path(__file__).parent


def handle(corpus, writable, path, data):
    if path == "/practice/templates":
        from ..sources import SOURCES

        registry = ", ".join(f"{key} — {value.name}" for key, value in SOURCES.items())
        return {
            "practice.schema.json": Document.model_json_schema(),
            "practice-prompt.md": (ROOT / "prompt.md").read_text(encoding="utf8")
            + "\nКодексы проекта\n"
            + registry,
            "practice-example.json": (ROOT / "example.json").read_text(encoding="utf8"),
        }
    if not corpus:
        raise ValueError("Подключите корпус в config.toml")
    library = Library(corpus)
    if path == "/practice/catalog":
        return library.catalog()
    if path == "/practice/document":
        return library.document(data["id"])
    if path == "/practice/preview":
        return library.preview(parse(data.get("document")))
    if path == "/practice/import":
        if not writable:
            raise ValueError("Для импорта требуется corpus.allow_import = true")
        return library.save(parse(data.get("document")), data.get("token"))
    if path == "/practice/read":
        return read(corpus.index, data["id"])
    if path == "/practice/search":
        query = data["query"].strip()
        if not query:
            raise ValueError("Введите вопрос или ID узла")
        if ":art-" in query:
            get_source(query.split(":")[0])
            return search(corpus.index, node=query, limit=100)
        return search(corpus.index, vector=corpus.index.ai.vector(query), limit=20)
    raise ValueError("Неизвестная операция практики")
