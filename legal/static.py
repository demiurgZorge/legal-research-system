"""Only public frontend resources are addressable over HTTP."""

from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).with_name("frontend")
TYPES = {".js": "text/javascript", ".css": "text/css"}


def public_files():
    files = {"/": (ROOT / "index.html", "text/html")}
    for path in ROOT.rglob("*"):
        if path.suffix in TYPES and path.is_file() and path.resolve().is_relative_to(ROOT.resolve()):
            files["/" + path.relative_to(ROOT).as_posix()] = (path, TYPES[path.suffix])
    return files


ASSETS = public_files()


def asset(url):
    return ASSETS.get(urlsplit(url).path)
