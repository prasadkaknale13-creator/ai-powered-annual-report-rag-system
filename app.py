import os
import tempfile

from flask import Flask, jsonify, render_template, request

import config
from chunking import build_chunks
from extraction import extract_document
from providers import get_provider
from qa_engine import QAEngine

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 200 * 1024 * 1024
STATE = {"engine": None, "filename": None, "stats": None}


@app.route("/")
def index():
    return render_template("index.html", provider=config.PROVIDER)


@app.route("/upload", methods=["POST"])
def upload():
    f = request.files.get("file")
    if not f or not f.filename.lower().endswith(".pdf"):
        return jsonify(error="Please upload a PDF."), 400
    try:
        provider = get_provider(config.PROVIDER)
    except Exception as exc:
        return jsonify(error=f"Provider setup failed: {exc}"), 500
    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        f.save(tmp.name)
    try:
        elements, page_texts, stats = extract_document(tmp.name)   # PyMuPDF only
    finally:
        os.unlink(tmp.name)
    chunks = build_chunks(elements, config.MAX_CHUNK_CHARS)
    stats["chunks"] = len(chunks)
    STATE.update(engine=QAEngine(provider, chunks, page_texts), filename=f.filename, stats=stats)
    return jsonify(filename=f.filename, stats=stats, provider=provider.name)


@app.route("/ask", methods=["POST"])
def ask():
    if not STATE["engine"]:
        return jsonify(error="Upload an annual report first."), 400
    q = (request.get_json(silent=True) or {}).get("question", "").strip()
    if not q:
        return jsonify(error="Empty question."), 400
    try:
        return jsonify(STATE["engine"].ask(q))
    except Exception as exc:
        return jsonify(error=f"{type(exc).__name__}: {exc}"), 500


if __name__ == "__main__":
    app.run(port=5001, debug=False)
