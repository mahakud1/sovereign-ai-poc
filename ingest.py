"""Index documents in data/docs into the local vector database.

Usage:  python ingest.py
Re-run whenever you add, change or remove documents (it rebuilds the index).
"""
import re
import sys
import time
from collections import Counter

from pypdf import PdfReader
from docx import Document

from common import load_config, path, get_collection, embed, ollama_client

SUPPORTED = {".pdf", ".docx", ".txt", ".md"}


def read_pdf(fp):
    """Return list of (location_label, text) per page, with repeated headers/footers removed."""
    pages = [(p.extract_text() or "") for p in PdfReader(str(fp)).pages]
    line_counts = Counter(l.strip() for t in pages for l in set(t.splitlines()) if l.strip())
    repeated = {l for l, c in line_counts.items() if len(pages) > 1 and c == len(pages)}
    out = []
    for i, t in enumerate(pages, 1):
        lines = [l for l in t.splitlines()
                 if l.strip() and l.strip() not in repeated and not re.fullmatch(r"Page \d+", l.strip())]
        out.append((f"page {i}", "\n".join(lines)))
    return out


def read_docx(fp):
    """Return list of (location_label, text) per heading section."""
    sections, current, buf = [], "start", []
    for p in Document(str(fp)).paragraphs:
        txt = p.text.strip()
        if not txt:
            continue
        if p.style.name.lower().startswith("heading"):
            if buf:
                sections.append((current, "\n".join(buf)))
            current, buf = txt, [txt]
        else:
            buf.append(txt)
    if buf:
        sections.append((current, "\n".join(buf)))
    return sections


def read_text(fp):
    return [("text", fp.read_text(encoding="utf-8", errors="ignore"))]


def chunk(text, size, overlap):
    """Split on paragraph/line boundaries into ~size-char chunks with overlap."""
    parts = [p.strip() for p in re.split(r"\n+", text) if p.strip()]
    chunks, cur = [], ""
    for p in parts:
        if cur and len(cur) + len(p) + 1 > size:
            chunks.append(cur)
            cur = cur[-overlap:] + "\n" + p if overlap else p
        else:
            cur = f"{cur}\n{p}" if cur else p
    if cur:
        chunks.append(cur)
    return chunks


def main():
    cfg = load_config()
    docs_dir = path(cfg, "docs")
    files = sorted(f for f in docs_dir.iterdir() if f.suffix.lower() in SUPPORTED)
    if not files:
        sys.exit(f"No documents found in {docs_dir}")

    client = ollama_client(cfg)
    col = get_collection(cfg, reset=True)
    size, overlap = cfg["chunking"]["chunk_chars"], cfg["chunking"]["overlap_chars"]
    t0, total = time.time(), 0

    for fp in files:
        reader = {".pdf": read_pdf, ".docx": read_docx}.get(fp.suffix.lower(), read_text)
        ids, texts, metas = [], [], []
        for loc, text in reader(fp):
            for j, c in enumerate(chunk(text, size, overlap)):
                ids.append(f"{fp.name}::{loc}::{j}")
                texts.append(c)
                metas.append({"source": fp.name, "location": loc})
        for b in range(0, len(texts), 16):
            col.add(ids=ids[b:b + 16], documents=texts[b:b + 16], metadatas=metas[b:b + 16],
                    embeddings=embed(cfg, texts[b:b + 16], client))
        total += len(texts)
        print(f"  indexed {fp.name}: {len(texts)} chunks")

    print(f"Done: {len(files)} documents, {total} chunks in {time.time() - t0:.0f}s "
          f"-> {path(cfg, 'vector_db')}")


if __name__ == "__main__":
    main()
