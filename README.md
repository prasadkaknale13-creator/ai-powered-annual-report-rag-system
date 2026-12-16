# Valorem Advisors – AI Engineer Technical Assignment

Two independent projects, each with its own `requirements.txt`.

## Project 1 – BSE India Top Gainers (Playwright + Flask)
```bash
cd project1_bse_scraper
pip install -r requirements.txt && playwright install chromium
python app.py            # http://localhost:5000
python scraper.py        # console check; HEADLESS=0 to watch the browser
```
**Approach**
- Playwright (Chromium) with a realistic UA, `navigator.webdriver` hidden, `en-IN` locale.
- **Wait strategy:** `domcontentloaded`, then poll the page and every frame until a populated table (≥5 rows with LTP/Chg headers) appears – i.e. wait for DOM hydration rather than sleeping a fixed time.
- **Header-driven column mapping** (not fixed indexes), so a column re-order on BSE doesn't break extraction. Security code is read from the code column, or from the row's link URL.
- Fields: Security Code, Company Name, LTP, % Change. No financial wrappers used.
- Flask serves the table; scraping runs in a background thread (60 s TTL cache, "Refresh now" button, `/api/gainers` JSON). Failures are shown in the UI, and a screenshot + HTML dump is saved to `debug/`.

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
