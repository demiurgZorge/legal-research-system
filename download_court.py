"""Скачать оригиналы с court.gov.by. Python 3.11+, python -m pip install lxml

python download_court.py                 # обзоры
python download_court.py 25944           # постановления по экономической деятельности
python download_court.py plenum          # все разделы Пленума
python download_court.py URL             # один раздел или документ
Добавьте --out D:\\court для выбора папки, --refresh для повторной загрузки.
"""

import argparse
import json
import re
import time
from hashlib import sha256
from http.cookiejar import CookieJar
from pathlib import Path
from urllib.parse import unquote, urljoin, urlsplit
from urllib.request import HTTPCookieProcessor, build_opener

from lxml import html

SITE = "https://court.gov.by"
ROOTS = {"reviews": "/ru/justice_rb/praktice/obzory/", "plenum": "/ru/justice_rb/praktice/post_plen/"}
API = "/ru/public/pagination/getdocuments/?sectionId="
FILES = (".pdf", ".doc", ".docx", ".rtf", ".zip")
client = build_opener(HTTPCookieProcessor(CookieJar()))


def link(base, href):
    url = urljoin(base, href.strip()).split("#")[0]
    parts = urlsplit(url)
    if parts.scheme in ("https", "http") and parts.hostname in ("court.gov.by", "www.court.gov.by"):
        return url
    raise ValueError(f"Ссылка вне court.gov.by · {url}")


def get(url):
    time.sleep(1)
    with client.open(url, timeout=60) as response:
        data = response.read()
    if not data:
        raise ValueError("Пустой ответ")
    return data


def sections(url, seen):
    path = urlsplit(url).path.rstrip("/")
    if path in seen:
        return
    seen.add(path)
    source = get(url).decode("utf-8-sig")
    tree = html.fromstring(source)
    # Раскрытое подменю относится к выбранному разделу.
    for anchor in tree.xpath('//a[contains(@class,"tree-toggle") or contains(@class,"tree-link")]'):
        if urlsplit(urljoin(url, anchor.get("href",""))).path.rstrip("/") == path:
            for href in anchor.xpath('../ul/li/a[not(contains(@class,"disabled"))]/@href'):
                yield link(url, href)
            break
    ids = re.findall(r"/pagination/getdocuments/\?sectionId=(\d+)", source, re.I)
    if ids:
        yield from dict.fromkeys(ids)
    else:
        for href in tree.xpath('//*[@id="pageContent" or @id="documents" or contains(@class,"h-ugc")]//a/@href'):
            if urlsplit(href).path.lower().endswith(FILES + (".html",)):
                yield link(url, href)


def catalog(section):
    page, total = 1, 0
    while True:
        url = f"{SITE}{API}{section}&CurrentPage={page}&PageSize=15&TotalCount={total}"
        result = json.loads(get(url))
        total = int(result["totalCount"])
        fragment = html.fragment_fromstring(result["content"], create_parent=True)
        links = fragment.xpath('.//div[contains(@class,"document-link")]//a/@href')
        links.extend(h for h in fragment.xpath(".//a/@href") if urlsplit(h).path.lower().endswith(FILES))
        if not links and (total or fragment.text_content().strip()):
            raise ValueError(f"Нет ссылок в разделе {section}, страница {page}")
        for href in links:
            yield link(SITE, href)
        if page >= total:
            return
        page += 1


def save(url, folder, refresh):
    path = urlsplit(url).path
    ext = Path(path).suffix.lower()
    ext = ext if ext in FILES else ".html"
    name = re.sub(r"[^\w.-]", "_", unquote(Path(path).stem))[:95]
    target = folder / f"{name}_{sha256(url.encode()).hexdigest()[:12]}{ext}"
    existing = not refresh and target.is_file() and target.stat().st_size
    if existing:
        print("Уже есть", target)
        if ext != ".html":
            return []
    data = target.read_bytes() if existing else get(url)
    attachments = []
    if ext == ".html":
        tree = html.fromstring(data.decode("utf-8-sig"))
        body = tree.xpath('//div[contains(@class,"view-document")]//div[contains(@class,"h-ugc")]')
        if not body:
            raise ValueError("Не найден блок документа, проверьте страницу в браузере")
        for href in body[0].xpath(".//a/@href"):
            if urlsplit(href).path.lower().endswith(FILES):
                attachments.append(link(url, href))
    elif ext == ".pdf" and b"%PDF-" not in data[:1024]:
        raise ValueError("Вместо PDF получен другой ответ")
    elif data.lstrip().lower().startswith((b"<!doctype html",b"<html")):
        raise ValueError("Вместо файла получена HTML-страница")
    if existing:
        return attachments
    folder.mkdir(parents=True, exist_ok=True)
    tmp = target.with_suffix(ext + ".part")
    tmp.write_bytes(data)
    tmp.replace(target)
    print("Сохранено", target)
    return attachments


def main():
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("source", nargs="?", default="reviews")
    cli.add_argument("--out", type=Path, default=Path("court-downloads"))
    cli.add_argument("--refresh", action="store_true")
    args = cli.parse_args()
    source = ROOTS.get(args.source, args.source)
    pending = [source if source.isdigit() else link(SITE, source)]
    seen, menus = set(), set()
    count = errors = 0
    while pending:
        item = pending.pop(0)
        if item in seen:
            continue
        seen.add(item)
        try:
            if item.isdigit():
                print("Раздел", item)
                pending.extend(catalog(item))
            elif urlsplit(item).path.lower().endswith(FILES + (".html",)):
                pending.extend(save(item, args.out, args.refresh))
                count += 1
            else:
                print("Каталог", item)
                pending.extend(sections(item, menus))
        except Exception as exc:
            print("Ошибка", item, exc)
            errors += 1
    print(f"Файлов с учётом ранее скачанных · {count}. Ошибок · {errors}. Папка · {args.out.resolve()}")
    if not count:
        print("Документы не найдены. Проверьте адрес раздела и доступность сайта.")
    return int(bool(errors) or not count)


if __name__ == "__main__":
    raise SystemExit(main())
