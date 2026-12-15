from base64 import b64decode
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from .readers import office, sheets

READERS = {
    ".docx": office.word,
    ".doc": office.legacy_word,
    ".pdf": office.pdf,
    ".xlsx": sheets.xlsx,
    ".xls": sheets.xls,
}


def fragments(reader, raw):
    for label, text in reader(raw):
        text = text.strip()
        for i in range(0, len(text), 1600):
            part = f", часть {1 + i // 1600}" if len(text) > 1600 else ""
            yield label + part, text[i : i + 1600]


class Importer:
    def __init__(self, repo):
        self.repo = repo

    def save(self, case, name, content):
        if not name or len(name) > 255 or any(c in name for c in "/\\\0"):
            raise ValueError("Укажите имя файла без пути")
        ext = Path(name).suffix.lower()
        if ext not in READERS:
            raise ValueError("Выберите Word, Excel или PDF")
        raw = b64decode(content, validate=True)
        if not raw or len(raw) > 20 * 1024**2:
            raise ValueError("Нужен непустой файл до 20 МиБ")
        key = sha256(raw).hexdigest()
        if self.repo.existing(case, name, key):
            return dict(duplicate=True)
        try:
            if ext in (".docx", ".xlsx"):
                with ZipFile(BytesIO(raw)) as z:
                    if sum(f.file_size for f in z.infolist()) > 100 * 1024**2:
                        raise ValueError("Распакованный файл больше 100 МиБ")
            parts = []
            for item in fragments(READERS[ext], raw):
                parts.append(item)
                if len(parts) > 50000:
                    raise ValueError("Более 50 000 фрагментов. Разделите файл.")
        except ValueError:
            raise
        except Exception as exc:
            raise ValueError("Не удалось прочитать файл. Проверьте его формат и защиту.") from exc
        if not parts:
            raise ValueError("В документе нет доступного текста")
        self.repo.insert(case, name, key, raw, parts)
        return dict(duplicate=False)
