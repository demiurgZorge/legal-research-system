import subprocess
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory

from docx import Document
from docx.text.paragraph import Paragraph


def word(raw):
    doc = Document(BytesIO(raw))
    p = t = 0
    for block in doc.iter_inner_content():
        if isinstance(block, Paragraph):
            p += 1
            yield f"Абзац {p}", block.text
        else:
            t += 1
            for n, row in enumerate(block.rows, 1):
                yield f"Таблица {t}, строка {n}", " | ".join(c.text for c in row.cells)


def legacy_word(raw):
    with TemporaryDirectory() as folder:
        path = Path(folder) / "input.doc"
        path.write_bytes(raw)
        try:
            text = subprocess.check_output(["antiword", "-m", "UTF-8.txt", str(path)], timeout=30)
        except FileNotFoundError:
            raise ValueError("Для .doc нужен antiword в PATH. Можно сохранить файл как .docx.")
    for n, line in enumerate(text.decode().splitlines(), 1):
        yield f"Строка {n}", line


def pdf(raw):
    from pypdf import PdfReader

    reader = PdfReader(BytesIO(raw))
    if reader.is_encrypted:
        raise ValueError("Снимите пароль с PDF перед загрузкой")
    for n, page in enumerate(reader.pages, 1):
        text = page.extract_text() or ""
        if not text.strip():
            raise ValueError(
                f"Страница {n} без текста. Проверьте пустые страницы или выполните OCR перед загрузкой."
            )
        yield f"Страница {n}", text
