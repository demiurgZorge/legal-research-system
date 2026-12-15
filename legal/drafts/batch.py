"""Файлы существуют в памяти до успешного сохранения ответа."""

import re
from uuid import uuid4

from .blank import BlankDraft
from .excel import excel
from .pdf import pdf
from .word import word


class DraftBatch:
    def __init__(self):
        self.items = []
        self.words = {}

    def create(self, tool, model):
        if len(self.items) >= 6:
            return dict(status="draft_limit", message="До шести файлов в одном ответе")
        if tool in ("create_txt_draft", "create_word_draft") and not model.body:
            suffix = ".txt" if tool == "create_txt_draft" else ".docx"
            filename = model.title if model.title.lower().endswith(suffix) else model.title + suffix
            model = BlankDraft(filename=filename)
            tool = "create_blank_draft"
        if tool == "create_blank_draft":
            return self._add(
                model.filename, model.extension, model.render(), filename=model.filename
            )
        title = model.title
        total = None
        if tool == "create_excel_draft":
            ext = "xlsx"
            raw, total = excel(model)
        elif tool == "create_txt_draft":
            ext = "txt"
            raw = model.body.encode("utf-8")
        elif tool == "create_word_draft":
            ext = "docx"
            raw = word(title, model.body)
            self.words[title] = model.body
        elif tool == "create_pdf_draft":
            ext = "pdf"
            body = model.body or self.words.get(title)
            if not body:
                return dict(
                    status="missing_text",
                    message="Передай body или используй заголовок созданного Word",
                )
            raw = pdf(title, body)
        else:
            raise ValueError("Неизвестный тип черновика")
        return self._add(title, ext, raw, total)

    def _add(self, title, ext, raw, total=None, filename=None):
        stem = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", title)
        key = uuid4().hex
        filename = filename or f"Черновик - {' '.join(stem.split())[:90]} - {key[:8]}.{ext}"
        info = dict(id=key, title=title, filename=filename, ext=ext, total=total)
        self.items.append((info, raw))
        return dict(status="ok", draft=info)

    def metadata(self):
        return [info for info, _ in self.items]
