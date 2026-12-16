
## Project 2 – Provider-agnostic Annual Report Knowledge Engine
```bash
cd project2_annual_report_qa
pip install -r requirements.txt
cp .env.example .env     # set LLM_PROVIDER and the matching API key
python app.py            # http://localhost:5001
python tests/test_pipeline.py   # offline smoke test (stub LLM)
```
**Architecture**
| Module | Role |
|---|---|
| `extraction.py` | PyMuPDF only. `find_tables()` → Markdown tables (rows stay linked to year columns); remaining text read by block in reading order; headings detected via font size |
| `chunking.py` | Section-aware chunks with section + page metadata. Tables are never cut mid-row; oversized tables split by rows with the header repeated; table chunks get their preceding caption |
| `retrieval.py` | Dependency-free BM25 (table chunks lightly boosted) |
| `providers/` | `LLMProvider` ABC + OpenAI / Gemini / Anthropic adapters, chosen by `LLM_PROVIDER` in `.env`; SDKs imported lazily |
| `qa_engine.py` | Strict JSON contract: answer + page-level citations with verbatim excerpts |

**Audit trail:** every cited excerpt is re-checked in code against the text of the cited page (whitespace/pipe-insensitive) and flagged ✓/⚠ in the UI. If the model returns no supported answer, the engine returns exactly `Information not found in the provided document`.
The PDF is never sent to any LLM – models only see extracted text/Markdown.

**Known limitations:** scanned/image-only PDFs need OCR (not included; the UI warns when pages have little text); tables spanning pages are kept as separate chunks; retrieval is lexical (BM25) – embeddings could be added behind the same interface.
