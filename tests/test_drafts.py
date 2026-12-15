import json
from base64 import b64decode
from io import BytesIO
from unittest import TestCase
from unittest.mock import Mock

from docx import Document
from openpyxl import load_workbook
from pypdf import PdfReader

from legal.agent.runner import ResearchAgent
from legal.drafts.excel import excel
from legal.drafts.inputs import Calculation
from legal.drafts.pdf import pdf
from legal.storage.archive import Archive

ROWS = [
    dict(basis="=1+2", kind="daily", amount=1000, rate=0.1, start="2026-04-01", end="2026-04-10"),
    dict(
        basis="п. 3",
        kind="annual",
        amount=3660,
        rate=10,
        start="2024-02-29",
        end="2024-02-29",
        year_days=366,
    ),
    dict(basis="п. 4", kind="percent", amount=100, rate=2.5),
    dict(basis="п. 5", kind="fixed", amount=10),
]


def command(name, **args):
    return dict(type="function", function=dict(name=name, arguments=json.dumps(args)))


class DraftTests(TestCase):
    def setUp(self):
        self.store = Archive(":memory:")
        self.addCleanup(self.store.db.close)
        self.ai = Mock(model="test", space="test", max_rounds=5)
        self.ai.vector.return_value = [1.0, 0]
        self.ai.json.return_value = {}
        self.agent = ResearchAgent(self.store, self.ai)

    def test_txt_preserves_whitespace_and_stays_in_case_drafts(self):
        body = "  Перечень документов\n\n\t1. Акт № 7\n"
        self.ai.decide.side_effect = [
            dict(content="", tool_calls=[command("create_txt_draft", title="Список", body=body)]),
            dict(content="Готово"),
            dict(content="Проверено"),
        ]
        report = self.agent.ask("Создай TXT", dialog="А")
        (meta,) = report["drafts"]
        self.assertTrue(meta["filename"].endswith(".txt"))
        self.assertEqual(self.store.drafts.list("А")[0]["run_id"], report["id"])
        file = self.store.drafts.download("А", meta["id"])
        self.assertEqual(b64decode(file["content"]), body.encode("utf-8"))
        self.assertFalse(self.store.drafts.list("Б"))
        self.assertFalse(self.store.documents.outline("А")["files"])
        self.agent.ask("Что есть в деле?", dialog="А")
        self.assertNotIn("Акт № 7", str(self.ai.decide.call_args))

    def test_tool_calls_and_download(self):
        self.ai.decide.side_effect = [
            dict(
                content="",
                tool_calls=[
                    command("create_excel_draft", title="Расчёт", currency="BYN", rows=ROWS),
                    command(
                        "create_word_draft",
                        title="Претензия",
                        body="## Основание\nООО «Альфа» & <текст>",
                    ),
                    command("create_pdf_draft", title="Претензия"),
                ],
            ),
            dict(content="Готово"),
        ]
        report = self.agent.ask("Создай Word, Excel и PDF", dialog="А")
        self.assertEqual(len(report["drafts"]), 3)
        self.assertFalse(report["evidence"])
        self.assertFalse(self.store.documents.files("А"))
        self.assertEqual(report["drafts"], self.store.history("А")[0]["drafts"])
        self.assertEqual(len(self.store.drafts.list("А")), 3)
        files = {}
        for meta in report["drafts"]:
            with self.assertRaises(ValueError):
                self.store.drafts.download("Б", meta["id"])
            files[meta["ext"]] = BytesIO(
                b64decode(self.store.drafts.download("А", meta["id"])["content"])
            )
        self.assertEqual(Document(files["docx"]).paragraphs[-1].text, "ООО «Альфа» & <текст>")
        self.assertIn("ООО «Альфа» & <текст>", PdfReader(files["pdf"]).pages[0].extract_text())
        s = load_workbook(files["xlsx"], data_only=True).active
        self.assertEqual([s[f"I{i}"].value for i in range(6, 11)], [10, 1, 2.5, 10, 23.5])
        self.assertEqual(s["G6"].value, 10)
        s = load_workbook(files["xlsx"]).active
        self.assertEqual(s["A6"].data_type, "s")
        self.assertIn("ROUND", s["I6"].value)
        self.assertIn("SUM(I6:I9)", s["I10"].value)

    def test_bad_data(self):
        for change in (
            dict(end="2025-01-01"),
            dict(amount=-1),
            dict(rate=0),
            dict(kind="annual"),
            dict(formula="=9"),
        ):
            with self.assertRaises(ValueError):
                Calculation.model_validate_json(
                    json.dumps(dict(title="Пени", currency="BYN", rows=[dict(ROWS[0], **change)]))
                )

    def test_interrupted_run(self):
        self.ai.decide.side_effect = [
            dict(
                content="", tool_calls=[command("create_word_draft", title="Проект", body="Текст")]
            ),
            RuntimeError(),
        ]
        with self.assertRaises(RuntimeError):
            self.agent.ask("Сделай черновик")
        self.assertFalse(self.store.drafts.list("default"))

    def test_rounded_total(self):
        _, total = excel(
            Calculation.model_validate_json(
                json.dumps(
                    dict(
                        title="Тест",
                        currency="BYN",
                        rows=[dict(basis="п.1", kind="percent", rate=0.5, amount=1)] * 2,
                    )
                )
            )
        )
        self.assertEqual(total, "0.02 BYN")

    def test_pdf_pages(self):
        pages = PdfReader(BytesIO(pdf("Заявление", "Текст заявления\n" * 140))).pages
        self.assertGreater(len(pages), 2)
        for p in pages:
            self.assertIn("ЧЕРНОВИК", p.extract_text())
