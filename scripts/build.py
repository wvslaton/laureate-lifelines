#!/usr/bin/env python3
"""Build the page: src/template.html + data/*.json -> site/index.html (one self-contained file).

    python scripts/build.py

Needs only Python 3.9 or later.
"""
import base64
import json
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA, SRC, SITE = ROOT / "data", ROOT / "src", ROOT / "site"

LATIN = ("U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,"
         "U+2000-206F,U+20AC,U+2122,U+2212")
LATIN_EXT = ("U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,"
             "U+1E00-1E9F,U+1EF2-1EFF,U+2020")
FONTS = [
    ("Libre Franklin", "100 900", "libre-franklin-latin-wght-normal.woff2", LATIN),
    ("Libre Franklin", "100 900", "libre-franklin-latin-ext-wght-normal.woff2", LATIN_EXT),
    ("Libre Baskerville", "400", "libre-baskerville-latin-400-normal.woff2", LATIN),
    ("Libre Baskerville", "400", "libre-baskerville-latin-ext-400-normal.woff2", LATIN_EXT),
]


def load(name):
    return json.loads((DATA / name).read_text(encoding="utf-8"))


def compact(value):
    # "</" would end the script block early if it ever appeared in a citation
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def b64(path):
    return base64.b64encode(path.read_bytes()).decode()


def main():
    fonts = "\n".join(
        f'@font-face{{font-family:"{family}";font-weight:{weight};font-display:swap;'
        f'src:url(data:font/woff2;base64,{b64(SRC / "fonts" / name)}) format("woff2");'
        f"unicode-range:{chars}}}"
        for family, weight, name, chars in FONTS
    )
    flags = {
        "src": "data:image/png;base64," + b64(SRC / "flags.png"),
        "at": json.loads((SRC / "flags.json").read_text(encoding="utf-8")),
    }
    # "nid" (Nobel Foundation id) is only used by update.py
    people = [{k: v for k, v in p.items() if k != "nid"} for p in load("people.json")]
    parts = {
        "/*FONTS*/": fonts,
        "/*AS_OF*/": compact(load("status.json")["as_of"]),
        "/*PEOPLE*/": ",\n".join(compact(p) for p in people),
        "/*EARLIER*/": compact(load("earlier_teachers.json")),
        "/*FAMILY*/": compact(load("family.json")),
        "/*SOLVAY*/": compact(load("solvay.json")),
        "/*GAPS*/": compact(load("gap_notes.json")),
        "/*EVENTS*/": compact(load("events.json")),
        "/*FLAGS*/": compact(flags),
    }
    page = (SRC / "template.html").read_text(encoding="utf-8")
    for marker, text in parts.items():
        if page.count(marker) != 1:
            raise SystemExit(f"template.html should contain {marker} exactly once")
        page = page.replace(marker, text)
    SITE.mkdir(exist_ok=True)
    out = SITE / "index.html"
    out.write_text(page, encoding="utf-8")
    shutil.copytree(SRC / "public", SITE, dirs_exist_ok=True)  # published exactly as they are
    print(f"Built {out.relative_to(ROOT)}: {len(people)} laureates, {out.stat().st_size // 1024} KB")


if __name__ == "__main__":
    main()
