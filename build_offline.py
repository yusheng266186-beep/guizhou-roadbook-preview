"""Pack the current site and its existing local photos into one offline HTML."""
from base64 import b64encode
from functools import cache
import json
from pathlib import Path
import re

SITE = Path(__file__).resolve().parent / "site"
ASSETS = SITE / "assets"
MIME_TYPES = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".webp": "image/webp",
    ".woff2": "font/woff2",
}
PATH = re.compile(r"""assets/[A-Za-z0-9._/-]+\.(?:jpg|jpeg|png|webp|woff2)""")


@cache
def data_url(name):
    path = (ASSETS / name).resolve()
    if not path.is_relative_to(ASSETS):
        raise ValueError(f"Asset leaves site directory: {name}")
    mime = MIME_TYPES[path.suffix]
    return f"data:{mime};base64," + b64encode(path.read_bytes()).decode("ascii")


def replace_assets(markup):
    return PATH.sub(lambda match: data_url(match[0].removeprefix("assets/")), markup)


def build():
    page = (SITE / "index.html").read_text(encoding="utf-8")
    page = re.sub(r'<link rel="preload" as="image"[^>]*>\n', "", page)
    for name in ("edition-fonts.css", "edition.css"):
        link = f'<link rel="stylesheet" href="{name}" data-edition-style>'
        assert link in page, f"Missing style {name}"
        page = page.replace(link, "<style>\n" + (SITE / name).read_text() + "</style>", 1)
    script = '<script src="reading.js" data-edition-reading></script>'
    assert script in page
    reading = (SITE / "reading.js").read_text()
    assert "</script" not in reading.lower()
    page = page.replace(script, "<script>\n" + reading + "</script>", 1)
    page = page.replace('<html lang="zh-CN">', '<html lang="zh-CN" data-edition-offline>', 1)
    page = replace_assets(page)
    resources = {
        path.relative_to(ASSETS).as_posix(): data_url(path.relative_to(ASSETS).as_posix())
        for path in sorted(ASSETS.rglob("*"))
        if path.is_file() and MIME_TYPES.get(path.suffix, "").startswith("image/")
    }
    data = json.dumps(resources, separators=(",", ":")).replace("</", "<\\/")
    page = page.replace(
        '<script id="trip-data"',
        f'<script id="embedded-media" type="application/json">{data}</script>\n<script id="trip-data"',
        1,
    )
    assert 'id="embedded-media"' in page
    output = SITE / "guizhou-offline.html"
    output.write_text(page, encoding="utf-8")
    print(f"{output.name} · {len(resources)} embedded images · {output.stat().st_size:,} bytes")


if __name__ == "__main__":
    build()
