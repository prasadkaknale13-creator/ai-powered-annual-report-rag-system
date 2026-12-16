"""Section-aware chunking that never splits a table at an arbitrary boundary."""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Chunk:
    id: int
    section: str
    kind: str                      # "text" | "table"
    pages: list[int] = field(default_factory=list)
    text: str = ""

    def render(self) -> str:
        pg = ",".join(map(str, self.pages))
        return f"[Chunk {self.id} | Section: {self.section} | Pages: {pg}]\n{self.text}"


def _split_table(md: str, max_chars: int) -> list[str]:
    if len(md) <= max_chars:
        return [md]
    lines = md.split("\n")
    head, rows = lines[:2], lines[2:]          # keep header row on every part
    parts, cur = [], list(head)
    for r in rows:
        if len("\n".join(cur + [r])) > max_chars and len(cur) > 2:
            parts.append("\n".join(cur))
            cur = list(head)
        cur.append(r)
    parts.append("\n".join(cur))
    return parts


def build_chunks(elements, max_chars: int = 3500, min_chars: int = 800) -> list[Chunk]:
    chunks: list[Chunk] = []
    section = "Front matter"
    buf: list[str] = []
    buf_pages: list[int] = []
    buf_section = section
    last_page = None
    context = ""   # short line preceding a table (e.g. "Consolidated Balance Sheet")

    def flush():
        nonlocal buf, buf_pages, last_page
        if buf:
            chunks.append(Chunk(len(chunks), buf_section, "text",
                                sorted(set(buf_pages)), "\n".join(buf)))
        buf, buf_pages, last_page = [], [], None

    for el in elements:
        if el.kind == "heading":
            if sum(map(len, buf)) >= min_chars:
                flush()
            section = el.text
            context = el.text
            if not buf:
                buf_section = section
            buf.append(el.text)
            buf_pages.append(el.page)
            last_page = el.page if last_page is None else last_page
            continue

        if el.kind == "table":
            flush()
            for part in _split_table(el.text, max_chars):
                body = f"[Page {el.page}]\n{context}\n{part}" if context else f"[Page {el.page}]\n{part}"
                chunks.append(Chunk(len(chunks), section, "table", [el.page], body))
            buf_section = section
            continue

        # plain text
        if not buf:
            buf_section = section
        if sum(map(len, buf)) + len(el.text) > max_chars:
            flush()
            buf_section = section
        if last_page != el.page:
            buf.append(f"[Page {el.page}]")
            last_page = el.page
        buf.append(el.text)
        buf_pages.append(el.page)
        if len(el.text) < 150:
            context = el.text
    flush()
    return chunks
