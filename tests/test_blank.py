import json
import unittest
from base64 import b64decode
from io import BytesIO
from unittest.mock import Mock

from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader

from legal.agent.activity import for_browser
from legal.agent.nodes.blank import blank_filename
from legal.agent.runner import ResearchAgent
from legal.storage.archive import Archive


def call(args):
    return dict(
        content="",
        tool_calls=[
            dict(
                type="function", function=dict(name="create_txt_draft", arguments=json.dumps(args))
            )
        ],
    )


class BlankTests(unittest.TestCase):
    def setUp(self):
        self.store = Archive(":memory:")
        self.addCleanup(self.store.db.close)
        self.ai = Mock(model="test", space="test", max_rounds=30)
        self.ai.json.return_value = {}
        self.ai.vector.return_value = [1.0, 0.0]
        self.corpus = Mock()
        self.corpus.lexical.return_value = []
        self.corpus.retrieve.return_value = []
        self.agent = ResearchAgent(self.store, self.ai, self.corpus)

    def create(self, name):
        report = self.agent.ask(f'создай пустой документ с названием "{name}"', "Алтавиком", "gk")
        self.assertEqual(report["steps"], 0)
        self.assertEqual([s["stage"] for s in report["trace"]], ["blank"])
        self.assertFalse(self.ai.mock_calls)
        self.assertFalse(self.corpus.mock_calls)
        self.assertFalse(report["candidates"])
        (item,) = report["drafts"]
        self.assertEqual(item["filename"], name)
        self.assertFalse(self.store.drafts.list("Другой"))
        return b64decode(self.store.drafts.download("Алтавиком", item["id"])["content"])

    def test_exact_requests(self):
        self.assertEqual(self.create("иск_амберхоп.txt"), b"")
        doc = Document(BytesIO(self.create("иск_амберхоп.docx")))
        self.assertFalse(any(p.text for p in doc.paragraphs))
        self.assertFalse(doc.tables)
        self.assertTrue(doc.sections[0].header.is_linked_to_previous)
        self.assertTrue(doc.sections[0].footer.is_linked_to_previous)

    def test_other_formats(self):
        self.assertIsNone(load_workbook(BytesIO(self.create("Дело.xlsx"))).active["A1"].value)
        pdf = PdfReader(BytesIO(self.create("Дело.pdf")))
        self.assertEqual(len(pdf.pages), 1)
        self.assertFalse(pdf.pages[0].extract_text())

    def test_intent(self):
        self.assertEqual(blank_filename("Создайте пустой файл «Акт № 5.docx»."), "Акт № 5.docx")
        self.assertIsNone(blank_filename("Создай пустой файл а.txt и проверь договор"))
        self.assertIsNone(blank_filename("Создай иск по материалам дела"))
        self.assertIsNone(blank_filename("Создай пустой файл а.txt и файл б.pdf"))
        with self.assertRaises(ValueError):
            blank_filename("Создай пустой файл ../а.txt")

    def test_invalid_repeat(self):
        self.ai.decide.return_value = call({"title": "test.txt"})
        report = self.agent.ask("Составь список в TXT")
        self.assertEqual(report["steps"], 2)
        self.assertEqual(report["stop"], "repeated")
        self.assertIn("body", str(for_browser(report)["activity"]))
        self.assertFalse(self.store.drafts.list("default"))

    def test_empty_body_and_corrected_call(self):
        self.ai.decide.side_effect = [
            call({"title": "test.txt"}),
            call({"title": "test.txt", "body": ""}),
            dict(content="OK"),
        ]
        report = self.agent.ask("Нужен TXT без содержимого")
        self.assertEqual(report["drafts"][0]["filename"], "test.txt")
        self.assertEqual(report["steps"], 3)
