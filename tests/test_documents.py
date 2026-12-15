import json
import unittest
from base64 import b64encode
from io import BytesIO
from unittest.mock import Mock

from docx import Document
from openpyxl import Workbook
from pypdf import PdfWriter
from pypdf.generic import DecodedStreamObject, DictionaryObject, NameObject

from legal.agent.prompts import ANSWER
from legal.service import Service
from legal.storage.archive import Archive


def office(file):
    buf = BytesIO()
    file.save(buf)
    return buf.getvalue()


def contract(text):
    doc = Document()
    doc.add_paragraph(text)
    doc.add_table(1, 1).cell(0, 0).text = "Сумма 150"
    return office(doc)


def pdf(blank=False):
    writer = PdfWriter()
    page = writer.add_blank_page(width=300, height=300)
    if not blank:
        font = DictionaryObject(
            {
                NameObject("/Type"): NameObject("/Font"),
                NameObject("/Subtype"): NameObject("/Type1"),
                NameObject("/BaseFont"): NameObject("/Helvetica"),
            }
        )
        page["/Resources"][NameObject("/Font")] = DictionaryObject({NameObject("/F1"): font})
        stream = DecodedStreamObject()
        stream.set_data(b"BT /F1 12 Tf 20 130 Td (Contract No. 7) Tj ET")
        page[NameObject("/Contents")] = stream
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


class CaseTests(unittest.TestCase):
    def setUp(self):
        self.store = Archive(":memory:")
        self.addCleanup(self.store.db.close)
        self.ai = Mock(model="test", space="test", max_rounds=4)
        self.ai.json.return_value = {"summary": "Резюме"}
        self.service = Service(self.store, self.ai, None)

    def call(self, action, case="А", **kw):
        return self.service.handle("/case/" + action, dict(dialog=case, **kw))

    def upload(self, raw, name="Договор.docx", case="А"):
        return self.call("upload", case, name=name, content=b64encode(raw).decode())

    def test_storage_and_navigation(self):
        raw = contract("ПОСТАВКА")
        self.upload(raw)
        self.assertTrue(self.upload(raw)["duplicate"])
        self.assertEqual(
            self.store.db.execute("SELECT original FROM case_files").fetchone()[0], raw
        )
        self.assertEqual(self.call("read", query="поставка")[0]["num"], 1)
        self.assertIn("Таблица", self.call("read", start=2)[0]["label"])
        self.assertFalse(self.call("read", "Б", document_id=1))
        with self.assertRaises(ValueError):
            self.call("study", "Б", document_id=1)
        self.assertFalse(self.ai.mock_calls)

    def test_case_versions(self):
        raw = contract("Первый")
        self.upload(raw)
        with self.assertRaises(ValueError):
            self.call("brief")
        self.call("study", document_id=1)
        self.assertTrue(self.call("brief")["summary"])
        self.upload(contract("Второй"))
        self.assertTrue(self.call("list")["stale"])
        self.assertFalse(self.call("list")["summary"])
        self.assertFalse(self.call("read", document_id=1))
        self.upload(raw)
        self.assertTrue(self.call("list")["summary"])
        self.ai.json.side_effect = RuntimeError()
        with self.assertRaises(RuntimeError):
            self.call("study", document_id=1)
        self.assertTrue(self.call("list")["summary"])

    def test_excel_pdf(self):
        book = Workbook()
        book.active.title = "Расчёт"
        book.active.append([15, "=A1*10"])
        self.upload(office(book), "Суммы.xlsx")
        row = self.call("read", query="расчёт")[0]
        self.assertIn("B1 =A1*10", row["body"])
        self.upload(pdf(), "Claim.pdf")
        self.assertEqual(self.call("read", query="contract")[0]["label"], "Страница 1")
        with self.assertRaisesRegex(ValueError, "OCR"):
            self.upload(pdf(True), "Claim.pdf")
        self.assertEqual(len(self.call("list")["files"]), 2)

    def test_agent_cites_only_read_parts(self):
        self.upload(contract("Поставка"))
        self.ai.vector.return_value = [1, 0]
        self.ai.json.side_effect = lambda task, payload: (
            dict(claims=[dict(text="Договор", sources=[1])]) if task == ANSWER else {}
        )

        def tool(name, **args):
            return dict(
                content=None,
                tool_calls=[
                    dict(type="function", function=dict(name=name, arguments=json.dumps(args)))
                ],
            )

        self.ai.decide.side_effect = [
            tool("search_in_document", query="Сумма"),
            tool("read_document", document_id=1, start=2),
            dict(content="готово"),
        ]
        report = self.service.handle("/ask", dict(dialog="А", question="Сумма?"))
        self.assertEqual(len(report["evidence"]), 1)
        self.assertEqual(report["evidence"][0]["point"], "case:1:2")
        self.assertEqual(report["claims"][0]["sources"], [1])
        self.assertIn("Договор.docx", report["evidence"][0]["title"])

    def test_large_document(self):
        self.upload(contract("Оплата " * 4400))
        self.call("study", document_id=1)
        self.assertGreater(self.ai.json.call_count, 3)
