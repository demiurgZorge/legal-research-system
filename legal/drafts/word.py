from io import BytesIO

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

MARK = "ЧЕРНОВИК   /   ДЛЯ ПРОВЕРКИ"


def paragraphs(body):
    for line in body.splitlines():
        line = line.strip()
        if line:
            yield line.startswith("## "), line.removeprefix("## ")


def word(title, body):
    doc = Document()
    page = doc.sections[0]
    page.page_width, page.page_height = Mm(210), Mm(297)
    page.left_margin, page.right_margin = Mm(28), Mm(20)
    page.top_margin = page.bottom_margin = Mm(24)
    regular = doc.styles["Normal"]
    regular.font.name = "Times New Roman"
    regular.font.size = Pt(12)
    regular.paragraph_format.line_spacing = 1.25
    mark = page.header.paragraphs[0].add_run(MARK)
    mark.font.size = Pt(9)
    mark.font.color.rgb = RGBColor.from_string("885526")
    footer = page.footer.paragraphs[0]
    footer.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    footer.add_run("Стр. ")
    number = OxmlElement("w:fldSimple")
    number.set(qn("w:instr"), "PAGE")
    footer._p.append(number)
    doc.core_properties.title = title
    doc.core_properties.author = "Правовая библиотека"
    doc.add_heading(title, 0)
    for heading, text in paragraphs(body):
        if heading:
            doc.add_heading(text, 1)
        else:
            doc.add_paragraph(text)
    buf = BytesIO()
    doc.save(buf)
    return buf.getvalue()
