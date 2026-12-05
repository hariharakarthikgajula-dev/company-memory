"""Load documents, parse their tag front matter, and split them into chunks.

Each chunk keeps its document's metadata (id, title, date, tags) so answers can
cite their source and the answerer can see which source is newer.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

DOCS_DIR = Path(__file__).resolve().parent.parent / "data" / "docs"


@dataclass
class Document:
    id: str
    title: str
    doc_type: str
    effective_date: str
    tags: dict[str, list[str]]
    body: str
    path: str


@dataclass
class Chunk:
    chunk_id: str
    doc_id: str
    title: str
    doc_type: str
    effective_date: str
    text: str
    tags: dict[str, list[str]] = field(default_factory=dict)


TAG_KEYS = ("city", "industry", "event_type", "vendors", "year")


def parse_front_matter(raw: str) -> tuple[dict[str, str], str]:
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.S)
    if not m:
        raise ValueError("document is missing its --- front matter block")
    meta: dict[str, str] = {}
    for line in m.group(1).splitlines():
        if ":" in line:
            key, _, value = line.partition(":")
            meta[key.strip()] = value.strip()
    for required in ("id", "title", "doc_type", "effective_date"):
        if not meta.get(required):
            raise ValueError(f"front matter is missing '{required}'")
    return meta, m.group(2).strip()


def load_documents(docs_dir: Path = DOCS_DIR) -> list[Document]:
    docs = []
    for path in sorted(docs_dir.glob("*.md")):
        meta, body = parse_front_matter(path.read_text(encoding="utf-8"))
        tags = {
            k: [v.strip() for v in meta.get(k, "").split(",") if v.strip()]
            for k in TAG_KEYS
        }
        docs.append(Document(meta["id"], meta["title"], meta["doc_type"],
                             meta["effective_date"], tags, body, path.name))
    return docs


def _split_sentences(text: str) -> list[str]:
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+(?=[A-Z])", text) if s.strip()]


def chunk_document(doc: Document, max_chars: int = 500) -> list[Chunk]:
    """Tables -> one chunk per row (header repeated). Prose -> sentence windows."""
    lines = doc.body.splitlines()
    pieces: list[str] = []
    if lines and lines[0].lstrip().startswith("|"):
        header = lines[0].strip()
        for row in lines[2:]:
            if row.strip().startswith("|"):
                pieces.append(f"{header}\n{row.strip()}")
    else:
        current = ""
        for sentence in _split_sentences(doc.body):
            if current and len(current) + len(sentence) > max_chars:
                pieces.append(current.strip())
                # overlap: carry the last sentence so context isn't cut mid-thought
                current = _split_sentences(current)[-1] + " "
            current += sentence + " "
        if current.strip():
            pieces.append(current.strip())
    return [
        Chunk(f"{doc.id}#{i + 1}", doc.id, doc.title, doc.doc_type,
              doc.effective_date, text, doc.tags)
        for i, text in enumerate(pieces)
    ]


def build_chunks(docs_dir: Path = DOCS_DIR) -> list[Chunk]:
    return [c for d in load_documents(docs_dir) for c in chunk_document(d)]
