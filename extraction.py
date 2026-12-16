"""Layout-aware PDF extraction using PyMuPDF only.

* Tables are detected with page.find_tables() and emitted as Markdown so every
  row stays linked to its year columns.
* Remaining text is read block-by-block in reading order (not as a raw dump).
* Headings are detected from font size so chunks can carry section metadata.
"""
from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import fitz  # PyMuPDF (alias of `pymupdf`)


@dataclass
class Element:
    page: int      # 1-based
    kind: str      # "heading" | "text" | "table"
    text: str


def _md_table(rows) -> str:
    rows = [[(c or "").replace("\n", " ").strip() for c in r] for r in rows]
    rows = [r for r in rows if any(r)]
    if len(rows) < 2:
        return ""
    width = max(len(r) for r in rows)
    rows = [r + [""] * (width - len(r)) for r in rows]
    keep = [i for i in range(width) if any(r[i] for r in rows)]  # drop empty columns
    if len(keep) < 2:
        return ""
    rows = [[r[i] for i in keep] for r in rows]
    out = ["| " + " | ".join(rows[0]) + " |", "|" + "---|" * len(keep)]
    out += ["| " + " | ".join(r) + " |" for r in rows[1:]]
    return "\n".join(out)


def _body_font_size(doc: fitz.Document, sample: int = 40) -> float:
    counts: Counter = Counter()
    step = max(1, len(doc) // sample)
    for i in range(0, len(doc), step):
        for b in doc[i].get_text("dict")["blocks"]:
            for line in b.get("lines", []):
                for s in line["spans"]:
                    counts[round(s["size"], 1)] += len(s["text"])
    return counts.most_common(1)[0][0] if counts else 10.0


def _block_text(block) -> tuple[str, float, bool]:
    lines, max_size, all_bold = [], 0.0, True
    for line in block["lines"]:
        txt = "".join(s["text"] for s in line["spans"]).strip()
        if not txt:
            continue
        lines.append(txt)
        for s in line["spans"]:
            if s["text"].strip():
                max_size = max(max_size, s["size"])
                all_bold &= bool(s["flags"] & 16)
    return " ".join(lines), max_size, all_bold


def extract_document(path: str):
    """Returns (elements, page_texts{page: text}, stats)."""
    doc = fitz.open(path)
    body = _body_font_size(doc)
    elements: list[Element] = []
    page_texts: dict[int, str] = {}
    low_text_pages = 0

    for pno, page in enumerate(doc, start=1):
        try:
            found = page.find_tables().tables
        except Exception:
            found = []
        tables = []
        for t in found:
            md = _md_table(t.extract())
            if md:
                tables.append((fitz.Rect(t.bbox), md))
        tables.sort(key=lambda x: x[0].y0)

        page_elems: list[Element] = []
        pending = list(tables)

        def emit_tables_before(y):
            while pending and pending[0][0].y0 <= y:
                page_elems.append(Element(pno, "table", pending.pop(0)[1]))

        for b in page.get_text("dict", sort=True)["blocks"]:
            if b.get("type") != 0:
                continue
            rect = fitz.Rect(b["bbox"])
            if any((rect & tr).get_area() > 0.5 * max(rect.get_area(), 1) for tr, _ in tables):
                continue  # already captured as a table
            emit_tables_before(rect.y0)
            text, size, bold = _block_text(b)
            if not text:
                continue
            is_heading = len(text) < 120 and (
                size >= body * 1.25 or (bold and text.isupper() and len(text) < 80))
            page_elems.append(Element(pno, "heading" if is_heading else "text", text))
        emit_tables_before(float("inf"))

        elements.extend(page_elems)
        ptxt = "\n".join(e.text for e in page_elems)
        page_texts[pno] = ptxt
        if len(ptxt) < 100:
            low_text_pages += 1

    stats = {"pages": len(doc), "tables": sum(e.kind == "table" for e in elements),
             "low_text_pages": low_text_pages}
    doc.close()
    return elements, page_texts, stats
