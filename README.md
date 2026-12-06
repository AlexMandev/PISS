# Цифров двойник на мрежата за доставки с дронове в София (DroneDash)

Course project for „Проектиране и интегриране на софтуерни системи“ (ФМИ, СУ), 2026/27.

Team: Петър Добрев (8MI0600344), Александър Мандев (5MI0600297), Денис Каим (3MI0600294), Кристиян Димов (5MI0600358).

## Layout

| Path | What |
|---|---|
| `HW1_<fns>.md` / `.pdf` | D2, project scope (submitted) |
| `HW2_<fns>.md` / `.pdf` | D3, implementation plan (submitted) |
| `figures/` | Diagrams used in the deliverables |
| `reference/` | Course brief, recommended tools handout, last year's example documentation, each as PDF + Markdown |
| `build.py` | Builds a deliverable PDF from its Markdown |
| `CLAUDE.md` (= `AGENTS.md`) | Project context and writing rules for AI agents; worth a read for humans too |

## Building a PDF

Needs Python 3 and Google Chrome or Chromium.

```sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python build.py HW2
```

If Chrome isn't found, set `CHROME=/path/to/chrome`. To check fonts and page layout, install Poppler (`brew install poppler`) and use `pdffonts` / `pdftoppm`.
