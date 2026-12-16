from base64 import b64encode
from io import BytesIO

from PIL import Image, ImageOps

FORMATS = {
    ".jpg": "JPEG",
    ".jpeg": "JPEG",
    ".png": "PNG",
    ".webp": "WEBP",
    ".bmp": "BMP",
    ".tif": "TIFF",
    ".tiff": "TIFF",
}
MAX_PIXELS = 30_000_000
MAX_PAGES = 30


def read(raw, extension, recognize):
    with Image.open(BytesIO(raw), formats=[FORMATS[extension]]) as document:
        pages = getattr(document, "n_frames", 1)
        if pages > MAX_PAGES or (pages > 1 and document.format != "TIFF"):
            raise ValueError("Поддерживаются статические изображения и TIFF до 30 страниц")
        for index in range(pages):
            document.seek(index)
            if document.width * document.height > MAX_PIXELS:
                raise ValueError("Страница изображения превышает 30 мегапикселей")
            page = ImageOps.exif_transpose(document).convert("RGBA")
            page.thumbnail((2400, 2400))
            background = Image.new("RGB", page.size, "white")
            background.paste(page, mask=page.getchannel("A"))
            with BytesIO() as buffer:
                background.save(buffer, format="JPEG", quality=94)
                url = "data:image/jpeg;base64," + b64encode(buffer.getvalue()).decode("ascii")
            text = recognize(url)
            if text.strip():
                yield f"Страница {index + 1}", text
