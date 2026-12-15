from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import json
from .values import encode
from .service import Service
from .adapters import ServiceError


def handler_for(store, ai, corpus, allow_import=False):
    service = Service(store,ai,corpus,allow_import)
    class Handler(BaseHTTPRequestHandler):
        def reply(self, status, value, mime='application/json'):
            body = value.encode()
            self.send_response(status)
            self.send_header('Content-Type', mime+'; charset=utf-8')
            self.send_header('Cache-Control','no-store')
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if self.path in ('/app.js','/documents.js','/style.css'):
                mime = 'text/javascript' if self.path.endswith('js') else 'text/css'
                return self.reply(200,Path(__file__).with_name(self.path[1:]).read_text(encoding='utf8'),mime)
            if self.path != '/':
                return self.send_error(404)
            self.reply(200, Path(__file__).with_name('index.html').read_text(encoding='utf8'), 'text/html')

        def do_POST(self):
            if (self.headers.get('Origin') != 'http://127.0.0.1:8080' or
                    self.headers.get_content_type() != 'application/json'):
                return self.send_error(403)
            try:
                size = int(self.headers.get('Content-Length',0))
                if not 0 < size <= 32*1024*1024:
                    return self.send_error(413)
                item = json.loads(self.rfile.read(size))
                result = service.handle(self.path,item)
                self.reply(200,encode(result))
            except ServiceError as exc:
                self.reply(502,encode({'error':str(exc)}))
            except ValueError as exc:
                self.reply(400,encode({'error':str(exc)[:200]}))
            except Exception as exc:
                self.reply(500,encode({'error':type(exc).__name__}))

    return Handler


def serve(store, ai, corpus, allow_import=False):
    with HTTPServer(('127.0.0.1',8080),handler_for(store, ai, corpus)) as server:
        server.serve_forever()
