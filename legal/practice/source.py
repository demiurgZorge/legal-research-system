"""Нумерованный текст для модели и получение выдержек без генерации цитат."""

from base64 import b64decode
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from textwrap import wrap
from zipfile import ZipFile

from ..documents.readers import office
from ..jobs.context import checkpoint, Cancelled
from .schema import Excerpt


def blocks(raw, ext):
    if ext == ".txt":
        for i, line in enumerate(raw.decode("utf-8-sig").splitlines(), 1):
            yield f"Строка {i}", line
    elif ext == ".pdf":
        yield from office.pdf(raw)
    elif ext == ".docx":
        with ZipFile(BytesIO(raw)) as z:
            if sum(f.file_size for f in z.infolist()) > 100 * 1024**2:
                raise ValueError("Распакованный файл больше 100 МиБ")
        yield from office.word(raw)
    elif ext == ".doc":
        yield from office.legacy_word(raw)
    else:
        raise ValueError("Выберите PDF, DOCX, DOC или TXT в UTF-8")


@dataclass(frozen=True)
class Line:
    number: int
    locator: str
    text: str


def load_source(name, content):
    raw = b64decode(content, validate=True)
    if not raw or len(raw) > 20 * 1024**2:
        raise ValueError("Выберите непустой документ до 20 МиБ")
    lines = []
    size = 0
    try:
        for label, block in blocks(raw, Path(name).suffix.lower()):
            checkpoint()
            for line in block.splitlines():
                for part in wrap(line.strip(), width=350, break_on_hyphens=False):
                    size += len(part)
                    if size > 1_000_000 or len(lines) >= 50000:
                        raise ValueError("Слишком большой текст. Разделите документ.")
                    lines.append(Line(len(lines) + 1, label, part))
    except UnicodeDecodeError as exc:
        raise ValueError("Сохраните TXT в UTF-8") from exc
    except (ValueError, Cancelled):
        raise
    except Exception as exc:
        raise ValueError(
            "Не удалось прочитать документ. Проверьте формат и защиту."
        ) from exc
    if not lines:
        raise ValueError("В документе нет текста")
    return "practice-" + sha256(raw).hexdigest()[:24], lines


def windows(lines, budget=4600):
    start = size = 0
    for i, line in enumerate(lines):
        cost = len(line.text) + 8
        if size and size + cost > budget:
            yield start, i
            start, size = i, 0
        size += cost
    yield start, len(lines)


def excerpt(lines, first, last):
    if not lines[0].number <= first <= last <= lines[-1].number:
        raise ValueError("Диапазон цитаты вне переданного фрагмента")
    block = lines[first - lines[0].number : last - lines[0].number + 1]
    label = block[0].locator
    if block[-1].locator != label:
        label += " — " + block[-1].locator
    return Excerpt(locator=label, quote="\n".join(x.text for x in block))
