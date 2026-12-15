import json
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from .adapters import ServiceError
from .jobs.api import Workspace
from .jobs.repository import Jobs, install
from .jobs.worker import Worker
from .service import Service
from .values import encode


def handler_for(store, ai, corpus, allow_import=False, concurrent=False):
    def dispatch(path, item):
        if not concurrent:
            return Service(store, ai, corpus, allow_import).handle(path, item)
        local = store.fork()
        with closing(local.db):
            return Workspace(local, ai, corpus, allow_import).handle(path, item)

    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, value, mime="application/json"):
            body = value.encode()
            self.send_response(status)
            self.send_header("Content-Type", mime + "; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path in (
                "/app.js",
                "/documents.js",
                "/drafts.js",
                "/workspace.js",
                "/preferences.js",
                "/tasks.js",
                "/context.js",
                "/style.css",
                "/workspace.css",
            ):
                mime = "text/javascript" if self.path.endswith("js") else "text/css"
                return self.reply(
                    200, Path(__file__).with_name(self.path[1:]).read_text(encoding="utf8"), mime
                )
            if self.path != "/":
                return self.send_error(404)
            self.reply(
                200, Path(__file__).with_name("index.html").read_text(encoding="utf8"), "text/html"
            )

        def do_POST(self):
            if (
                self.headers.get("Origin") != "http://127.0.0.1:8080"
                or self.headers.get_content_type() != "application/json"
            ):
                return self.send_error(403)
            try:
                size = int(self.headers.get("Content-Length", 0))
                if not 0 < size <= 32 * 1024 * 1024:
                    return self.send_error(413)
                item = json.loads(self.rfile.read(size))
                result = dispatch(self.path, item)
                self.reply(200, encode(result))
            except ServiceError as exc:
                self.reply(502, encode({"error": str(exc)}))
            except ValueError as exc:
                self.reply(400, encode({"error": str(exc)[:200]}))
            except Exception as exc:
                self.reply(500, encode({"error": type(exc).__name__}))

    return Handler


def serve(store, ai, corpus, allow_import=False):
    if str(store.path) == ":memory:":
        raise ValueError("Для веб-интерфейса нужен файл SQLite")
    with ThreadingHTTPServer(
        ("127.0.0.1", 8080), handler_for(store, ai, corpus, allow_import, True)
    ) as server:
        store.db.execute("PRAGMA journal_mode=WAL")
        install(store.db)
        Jobs(store.db).recover()
        worker = Worker(store, ai, corpus)
        worker.thread.start()
        try:
            server.serve_forever()
        finally:
            worker.stop.set()
            worker.thread.join(timeout=1)
