#!/usr/bin/env python3
"""Build a homework PDF from Markdown.

Usage: python3 build.py HW1   ->  reads HW1_<fns>.md, writes HW1_<fns>.pdf
The intermediate HTML goes to build/ (git-ignored).
Needs Google Chrome or Chromium; set CHROME=/path/to/binary if it isn't found.
"""
import os
import shutil
import subprocess
import sys
from pathlib import Path

import markdown

ROOT = Path(__file__).resolve().parent
FNS = "8MI0600344_5MI0600297_3MI0600294_5MI0600358"

CSS = """
@page { size: A4; margin: 1.8cm 2cm 2cm 2cm;
        @bottom-center { content: counter(page); font-family: "Times New Roman", serif; font-size: 10pt; } }
html { font-family: "Times New Roman", serif; font-size: 11pt; color: #000; }
body { margin: 0; line-height: 1.3; }
p { text-align: justify; margin: 0 0 0.5em 0; orphans: 2; widows: 2; }
h2 { font-size: 14pt; margin: 1em 0 0.4em 0; break-after: avoid; }
h3 { font-size: 12.5pt; margin: 0.85em 0 0.35em 0; break-after: avoid; }
ul, ol { margin: 0.2em 0 0.55em 0; padding-left: 1.6em; }
li { text-align: justify; margin-bottom: 0.15em; }
.title-block { text-align: center; border-bottom: 1px solid #bbb; padding-bottom: 0.6em; margin-bottom: 1em; }
.title-block p { text-align: center; margin: 0 0 0.45em 0; }
.title-block .doc-title { font-size: 14pt; font-weight: bold; margin-top: 0.6em; }
.title-block .doc-subtitle { font-size: 13pt; font-weight: bold; }
table { border-collapse: collapse; width: 100%; margin: 0.3em 0 0.9em 0; font-size: 10pt; line-height: 1.25;
        border-top: 1.2px solid #555; border-bottom: 1.2px solid #555; }
th, td { border: 0.6px solid #aaa; padding: 3px 6px; vertical-align: top; text-align: left; }
th { background: #eee; font-weight: bold; }
tr { break-inside: avoid; }
.caption { font-weight: bold; margin: 0.7em 0 0.25em 0; break-after: avoid; }
.fig { text-align: center; margin: 0.4em 0 0.2em 0; break-inside: avoid; }
.fig img { width: 94%; }
.refs li { text-align: left; font-size: 11pt; }
"""

CHROME_NAMES = ["google-chrome", "google-chrome-stable", "chromium", "chromium-browser", "chrome"]
CHROME_PATHS = [
    "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
    "/Applications/Chromium.app/Contents/MacOS/Chromium",
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
]


def find_chrome():
    if os.environ.get("CHROME"):
        return os.environ["CHROME"]
    for name in CHROME_NAMES:
        if path := shutil.which(name):
            return path
    for path in CHROME_PATHS:
        if Path(path).exists():
            return path
    sys.exit("Chrome/Chromium not found; set CHROME=/path/to/chrome")


def main():
    if len(sys.argv) != 2:
        sys.exit("usage: python3 build.py HW1")
    name = f"{sys.argv[1]}_{FNS}"
    src = ROOT / f"{name}.md"
    html_out = ROOT / "build" / f"{name}.html"
    pdf_out = ROOT / f"{name}.pdf"

    md = markdown.Markdown(extensions=["tables", "md_in_html", "attr_list", "sane_lists"])
    body = md.convert(src.read_text(encoding="utf-8"))
    html_out.parent.mkdir(exist_ok=True)
    html_out.write_text(
        '<!doctype html><html lang="bg"><head><meta charset="utf-8">'
        f"<title>{name}</title><style>{CSS}</style></head><body>{body}</body></html>",
        encoding="utf-8",
    )
    r = subprocess.run(
        [find_chrome(), "--headless", "--disable-gpu", "--no-pdf-header-footer",
         f"--print-to-pdf={pdf_out}", html_out.as_uri()],
        capture_output=True, text=True,
    )
    if r.returncode != 0 or not pdf_out.exists():
        sys.exit("chrome failed:\n" + r.stderr[-2000:])
    print(f"Built {pdf_out.name}")


if __name__ == "__main__":
    main()
