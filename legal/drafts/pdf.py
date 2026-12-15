import os
from functools import lru_cache
from io import BytesIO
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate

from .word import MARK, paragraphs


@lru_cache(maxsize=1)
def register_fonts():
    candidates = [
        (Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts", "arial.ttf", "arialbd.ttf"),
        (Path("/usr/share/fonts/truetype/dejavu"), "DejaVuSans.ttf", "DejaVuSans-Bold.ttf"),
        (Path("/System/Library/Fonts/Supplemental"), "Arial.ttf", "Arial Bold.ttf"),
    ]
    for folder, regular, bold in candidates:
        if (folder / regular).is_file() and (folder / bold).is_file():
            for name, font in [("CaseText", regular), ("CaseBold", bold)]:
                pdfmetrics.registerFont(TTFont(name, str(folder / font)))
            return
    raise ValueError("Установите Arial или DejaVu Sans, обычный и полужирный шрифты")


def frame(canvas, doc):
    canvas.saveState()
    canvas.setFont("CaseBold", 9)
    canvas.setFillColorRGB(0.51, 0.30, 0.10)
    canvas.drawString(doc.leftMargin, A4[1] - 43, MARK)
    canvas.setFont("CaseText", 9)
    canvas.drawRightString(A4[0] - doc.rightMargin, 34, f"Стр. {doc.page}")
    canvas.restoreState()


def pdf(title, body):
    register_fonts()
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=A4, title=title, author="Правовая библиотека", leftMargin=74, rightMargin=55
    )
    main = ParagraphStyle("text", fontName="CaseText", fontSize=11, leading=16, spaceAfter=8)
    heading = ParagraphStyle(
        "heading",
        parent=main,
        fontName="CaseBold",
        fontSize=13,
        leading=18,
        spaceBefore=10,
        keepWithNext=True,
        textColor="#234856",
    )
    heading1 = ParagraphStyle("title", parent=heading, fontSize=19, leading=24, spaceAfter=16)
    story = [Paragraph(escape(title), heading1)]
    for header, line in paragraphs(body):
        story.append(Paragraph(escape(line), heading if header else main))
    doc.build(story, onFirstPage=frame, onLaterPages=frame)
    return buf.getvalue()
