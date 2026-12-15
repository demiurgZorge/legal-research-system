"""Пустые файлы без текста, шаблонов и служебных отметок."""

import re
from io import BytesIO
from pathlib import PureWindowsPath

from docx import Document
from openpyxl import Workbook
from pydantic import Field, field_validator
from pypdf import PdfWriter

from .inputs import DraftInput


class BlankDraft(DraftInput):
    filename: str = Field(
        min_length=5,
        max_length=180,
        description="Только имя с расширением .docx, .xlsx, .pdf или .txt",
    )

    @field_validator("filename")
    @classmethod
    def validate_name(cls, name):
        stem, _, suffix = name.rpartition(".")
        if not stem.strip(". ") or suffix.lower() not in {"docx", "xlsx", "pdf", "txt"}:
            raise ValueError("Укажите имя с расширением .docx, .xlsx, .pdf или .txt")
        if (
            re.search(r'[<>:"/\\|?*\x00-\x1f]', name)
            or PureWindowsPath(name).is_reserved()
            or len(name.encode()) > 255
        ):
            raise ValueError("Укажите допустимое имя файла без пути")
        return name

    @property
    def extension(self):
        return self.filename.rsplit(".", 1)[1].lower()

    def render(self):
        buf = BytesIO()
        if self.extension == "docx":
            document = Document()
            document.add_paragraph()
            document.save(buf)
        elif self.extension == "xlsx":
            Workbook().save(buf)
        elif self.extension == "pdf":
            writer = PdfWriter()
            writer.add_blank_page(width=595.28, height=841.89)
            writer.write(buf)
        return buf.getvalue()
