import json
from http.server import HTTPServer, BaseHTTPRequestHandler
from threading import Thread
import unittest
from urllib.request import Request, urlopen
from urllib.error import HTTPError
from unittest.mock import patch
from legal import web
from legal.core import Archive, encode
from legal.adapters import LocalAI


class Stub(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        payload = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if payload.get("tools"):
            self.server.exchanges.append(payload)
            if payload["messages"][-1]["role"] == "tool":
                message = dict(role="assistant", content="Готово")
            else:
                call = dict(
                    id="test_call",
                    type="function",
                    function=dict(name="get_text", arguments=encode({"node_id": "tk:art-1"})),
                )
                message = dict(role="assistant", content=None, tool_calls=[call])
            result = dict(choices=[dict(message=message)])
        elif self.path == "/embed":
            result = {"embedding": [1.0, 0.0]}
        else:
            task = payload["messages"][0]["content"]
            answer = (
                dict(summary="срок", concepts=["день"])
                if "concepts" in task
                else dict(numbers=[1])
                if "numbers" in task
                else dict(claims=[dict(text="5", sources=[1])])
                if "claims" in task
                else dict(terms=[])
            )
            result = dict(choices=[dict(message=dict(content=encode(answer)))])
        self.send_response(200)
        self.end_headers()
        self.wfile.write(encode(result).encode())


class Integration(unittest.TestCase):
    def test_roundtrip(self):
        def start(handler):
            server = HTTPServer(("127.0.0.1", 0), handler)
            server.exchanges = exchanges
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            self.addCleanup(server.server_close)
            self.addCleanup(thread.join)
            self.addCleanup(server.shutdown)
            return "http://127.0.0.1:" + str(server.server_port)

        exchanges = []
        url = start(Stub)
        ai = LocalAI(
            dict(
                model="fake",
                embedding_model="unit",
                chat_url=url + "/chat",
                embedding_url=url + "/embed",
            )
        )
        import sqlite3

        connection = sqlite3.connect(":memory:", check_same_thread=False)
        self.addCleanup(connection.close)
        with patch("legal.storage.archive.sqlite3.connect", return_value=connection):
            store = Archive(":memory:")
        from legal.corpus import ExistingCorpus
        from unittest.mock import Mock

        corpus = ExistingCorpus(dict(postgres=""), ai)
        corpus.index.concepts = Mock(
            return_value=[dict(article_ids=["tk:art-1"], concept="срок", distance=0.1)]
        )
        corpus.index.summaries = Mock(
            return_value=[
                dict(
                    article_id="tk:art-1",
                    point_id="tk:art-1",
                    article_title="Срок",
                    summary="Возврат",
                    distance=0.1,
                )
            ]
        )
        corpus.index.texts = Mock(return_value={"tk:art-1": dict(text="5 дней", path=[])})
        corpus.nav.graph.execute_query = Mock(return_value=[dict(id="tk:art-1", title="Срок")])
        base = start(web.handler_for(store, ai, corpus))

        def post(route, **kwargs):
            req = Request(
                base + "/" + route,
                data=encode(kwargs).encode(),
                headers={"Origin": "http://127.0.0.1:8080", "Content-Type": "application/json"},
            )
            with urlopen(req, timeout=4) as response:
                return json.load(response)

        for route, mime in [
            ("/", "text/html"),
            ("/main.js", "text/javascript"),
            ("/styles/themes.css", "text/css"),
            ("/documents/reader.js?v=1", "text/javascript"),
        ]:
            with urlopen(base + route) as response:
                self.assertEqual(response.status, 200)
                self.assertEqual(response.headers.get_content_type(), mime)
        for route in ("/../web.py", "/%2e%2e/web.py", "/package.json", "/missing.js"):
            with self.assertRaises(HTTPError) as failure:
                urlopen(base + route)
            self.assertEqual(failure.exception.code, 404)
        self.assertEqual(post("case/list", dialog="Новое дело")["files"], [])
        self.assertEqual(len(post("info")["sources"]), 10)
        self.assertEqual(post("titles", ids=["tk:art-1:p-1", "tk:art-1"]), {"tk:art-1": "Срок"})
        self.assertEqual(post("check-embedding")["dimension"], 2)
        self.assertEqual(
            post("preview", kind="concepts", csv="concept,node_id\nсрок,tk:art-1")["unique"], 1
        )
        for name in ("concepts", "summaries"):
            self.assertTrue(post("tool", tool=name, args=dict(query="срок", source_id="tk")))
        self.assertEqual(
            post("tool", tool="get_text", args=dict(node_id="tk:art-1"))["text"], "5 дней"
        )
        self.assertEqual(post("tool", tool="find_articles", args=dict(query="1"))["status"], "ok")
        self.assertIn("study", post("study", point="x", article="x", title="X", text="5 дней"))
        report = post("ask", question="срок?")
        self.assertEqual(report["status"], "draft")
        self.assertTrue(any(step["requested"] for step in report["activity"]))
        self.assertNotIn("trace", report)
        self.assertEqual(len(exchanges), 2)
        self.assertEqual(exchanges[0]["tool_choice"], "auto")
        self.assertIn("get_text", [t["function"]["name"] for t in exchanges[0]["tools"]])
        reply = exchanges[1]["messages"][-1]
        self.assertEqual(reply["role"], "tool")
        self.assertEqual(reply["tool_call_id"], "test_call")
        self.assertIn("5 дней", reply["content"])
        self.assertEqual(post("history")[0]["evidence"][0]["original"], "5 дней")
