import unittest
from base64 import b64encode
from io import BytesIO
from unittest.mock import Mock

from PIL import Image

from legal.documents.api import CaseAPI
from legal.storage.archive import Archive


class ImageDocumentTests(unittest.TestCase):
    def test_upload_and_read_supported_images(self):
        store = Archive(":memory:")
        self.addCleanup(store.db.close)
        ai = Mock()
        ai.recognize_image.return_value = "Срок оплаты 10 дней"
        api = CaseAPI(store.documents, ai)
        page = Image.new("RGB", (96, 96), "white")
        for extension, image_format in [
            ("jpg", "JPEG"), ("png", "PNG"), ("webp", "WEBP"), ("bmp", "BMP"), ("tiff", "TIFF")
        ]:
            with self.subTest(extension=extension), BytesIO() as buffer:
                if extension == "tiff":
                    page.save(buffer, image_format, save_all=True, append_images=[page])
                else:
                    page.save(buffer, image_format)
                name = f"scan.{extension}"
                content = b64encode(buffer.getvalue()).decode()
                payload = dict(name=name, content=content)
                self.assertFalse(api.handle("/case/upload", extension, payload)["duplicate"])
                self.assertTrue(api.handle("/case/upload", extension, payload)["duplicate"])
                doc = store.db.execute(
                    "SELECT id FROM case_files WHERE dialog=?", (extension,)
                ).fetchone()[0]
                result = api.handle("/case/read", extension, dict(document_id=doc))
                self.assertIn("Срок оплаты 10 дней", str(result))
        self.assertEqual(ai.recognize_image.call_count, 6)
        self.assertTrue(ai.recognize_image.call_args.args[0].startswith("data:image/jpeg;base64,"))
