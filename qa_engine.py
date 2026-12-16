"""Provider-agnostic, citation-enforcing Q&A over extracted annual-report chunks."""
from __future__ import annotations

import json
import re

from config import NOT_FOUND, TOP_K
from providers.base import LLMProvider
from retrieval import BM25Index

SYSTEM = f"""You are an audit assistant answering questions about ONE corporate annual report.
Use ONLY the context chunks provided. Never use outside or training knowledge.
Tables are Markdown; each row's figures belong to the column headers (years) above them.
Reply with a single JSON object and nothing else:
{{"found": true|false,
  "answer": "concise answer, stating units/currency/year as in the document",
  "citations": [{{"page": <int, from the [Page N] marker>, "excerpt": "VERBATIM text or table row copied exactly from the context"}}]}}
Rules:
- Every claim must be backed by at least one citation with the exact page and a verbatim excerpt.
- If the context does not contain the answer, or it is ambiguous, return {{"found": false, "answer": "{NOT_FOUND}", "citations": []}}.
- Do not compute or infer beyond what the excerpts support; if you do simple arithmetic, show the figures used."""


def _norm(s: str) -> str:
    return re.sub(r"[\s|]+", "", s).lower()


def _parse_json(raw: str) -> dict:
    raw = raw.strip()
    raw = re.sub(r"^```(?:json)?|```$", "", raw, flags=re.M).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        m = re.search(r"\{.*\}", raw, flags=re.S)
        return json.loads(m.group()) if m else {}


class QAEngine:
    def __init__(self, provider: LLMProvider, chunks, page_texts):
        self.provider = provider
        self.index = BM25Index(chunks)
        self.page_norm = {p: _norm(t) for p, t in page_texts.items()}

    def ask(self, question: str) -> dict:
        hits = self.index.search(question, TOP_K)
        if not hits:
            return self._not_found()
        context = "\n\n---\n\n".join(c.render() for c in hits)
        user = f"CONTEXT:\n{context}\n\nQUESTION: {question}"
        data = _parse_json(self.provider.generate(SYSTEM, user))

        cites = []
        for c in data.get("citations") or []:
            try:
                page = int(c.get("page"))
            except (TypeError, ValueError):
                continue
            ex = str(c.get("excerpt", "")).strip()
            # Audit check: excerpt must literally exist on the cited page.
            verified = bool(ex) and _norm(ex) in self.page_norm.get(page, "")
            cites.append({"page": page, "excerpt": ex, "verified": verified})

        if not data.get("found") or not cites:
            return self._not_found()
        return {"found": True, "answer": data.get("answer", ""), "citations": cites,
                "all_verified": all(c["verified"] for c in cites),
                "provider": self.provider.name,
                "retrieved_pages": sorted({p for c in hits for p in c.pages})}

    def _not_found(self):
        return {"found": False, "answer": NOT_FOUND, "citations": [],
                "all_verified": True, "provider": self.provider.name, "retrieved_pages": []}
