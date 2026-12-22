"""Turn an uploaded document into searchable chunks.

- PDF pages that contain text: the text is taken out directly (exact, no AI involved).
- Scanned PDF pages and photos: Gemini transcribes the page into Markdown, keeping tables as tables.
Then small tables stay whole, big tables are split one row per chunk (header repeated), and other text
goes into ~500-character passages,
so uploaded documents are searched and quoted exactly like the five sample documents.
"""
from __future__ import annotations

import base64
import io
import re
from datetime import date

from .ingest import Chunk

MAX_PAGES = 10          # pages read from a PDF
MAX_SCANNED_PAGES = 5   # pages sent to Gemini (each is one model call; the free key allows ~10 a minute)
MIN_TEXT_CHARS = 40     # a PDF page with less text than this is treated as a scan
SMALL_TABLE_CHARS = 800 # tables shorter than this stay in one passage

TRANSCRIBE_PROMPT = ("Transcribe all the text on this page exactly as written, as Markdown. "
                     "Keep tables as Markdown tables. Do not summarise, correct or add anything. "
                     "If a word is unreadable, write [unreadable].")


def transcribe_image(llm, jpeg_bytes: bytes) -> str:
    """Gemini reads one page image and returns its text as Markdown."""
    b64 = base64.b64encode(jpeg_bytes).decode()
    resp = llm.client.chat.completions.create(
        model=llm.model, temperature=0,
        messages=[{"role": "user", "content": [
            {"type": "text", "text": TRANSCRIBE_PROMPT},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64," + b64}},
        ]}],
    )
    return (resp.choices[0].message.content or "").strip()


def _to_jpeg(pil_image) -> bytes:
    buf = io.BytesIO()
    img = pil_image.convert("RGB")
    img.thumbnail((2000, 2000))                    # keep uploads small; plenty for reading text
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def read_pages(llm, name: str, data: bytes, on_page=None) -> tuple[str, dict]:
    """Returns (markdown, info). info says how many pages were read and how."""
    info = {"pages": 0, "total": 0, "text_pages": 0, "scanned_pages": 0, "skipped_scans": 0}
    parts: list[str] = []
    if name.lower().endswith(".pdf"):
        import pypdfium2 as pdfium
        pdf = pdfium.PdfDocument(data)
        info["total"] = len(pdf)
        for i in range(min(len(pdf), MAX_PAGES)):
            if on_page:
                on_page(i + 1, min(len(pdf), MAX_PAGES))
            page = pdf[i]
            text = page.get_textpage().get_text_range().strip()
            if len(text) >= MIN_TEXT_CHARS:
                parts.append(text)
                info["text_pages"] += 1
            elif info["scanned_pages"] < MAX_SCANNED_PAGES:
                parts.append(transcribe_image(llm, _to_jpeg(page.render(scale=2).to_pil())))
                info["scanned_pages"] += 1
            else:
                info["skipped_scans"] += 1
            info["pages"] += 1
    else:
        from PIL import Image
        info["total"] = info["pages"] = info["scanned_pages"] = 1
        if on_page:
            on_page(1, 1)
        parts.append(transcribe_image(llm, _to_jpeg(Image.open(io.BytesIO(data)))))
    return "\n\n".join(parts), info


def markdown_to_chunks(md: str, doc_id: str, title: str, max_chars: int = 500) -> list[Chunk]:
    """Table rows stay whole (with their header); other text goes into ~500-character passages."""
    pieces: list[str] = []
    for block in re.split(r"\n\s*\n", md.replace("\r", "")):
        lines = [l for l in block.strip().splitlines() if l.strip()]
        if not lines:
            continue
        if lines[0].lstrip().startswith("|") and len(lines) > 2:
            table = "\n".join(l.strip() for l in lines)
            if len(table) <= SMALL_TABLE_CHARS:
                pieces.append(table)        # small table (an invoice): keep it whole so totals keep their context
            else:                           # big table (a rate sheet): one row per passage, header repeated
                header = lines[0].strip()
                pieces += [f"{header}\n{row.strip()}" for row in lines[2:] if row.strip().startswith("|")]
            continue
        for line in lines:                       # long text: fill passages up to max_chars
            if pieces and not pieces[-1].startswith("|") and len(pieces[-1]) + len(line) < max_chars:
                pieces[-1] += " " + line
            else:
                pieces.append(line)
    today = date.today().isoformat()
    return [Chunk(f"{doc_id}#{i + 1}", doc_id, title, "upload", today, text, {})
            for i, text in enumerate(pieces)]
