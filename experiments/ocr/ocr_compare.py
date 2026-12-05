"""Part C test: OCRia-nano (LiteParse, Nov 2026) vs Tesseract on a realistic scanned vendor invoice.

1. Render a fictional vendor invoice, then degrade it like a phone scan
   (slight rotation, blur, noise, JPEG compression, grey paper).
2. Parse the scan with both OCR engines through the same tool (`lit parse`).
3. Score 10 fields a finance or production person needs, and time each run.

Usage: python experiments/ocr/ocr_compare.py
"""
from __future__ import annotations

import io
import random
import re
import subprocess
import time
from pathlib import Path

from PIL import Image, ImageFilter
from playwright.sync_api import sync_playwright

HERE = Path(__file__).resolve().parent

# Ground truth: what a person would need to pull off this invoice.
FIELDS = {
    "vendor name": "SoundWave Pro",
    "GST number": "08AABCS1234F1Z5",
    "invoice number": "SWP/2025/0312",
    "invoice date": "18-03-2025",
    "event": "Product Launch",
    "line item": "Sound system with 2 technicians",
    "day rate": "55,000",
    "days": "2",
    "subtotal": "1,10,000",
    "total incl. GST": "1,29,800",
}

INVOICE_HTML = """<html><body style="font-family:Arial;width:800px;padding:40px;color:#111">
<h2 style="margin:0">SoundWave Pro</h2><div>Sound &amp; AV Rentals, MI Road, Jaipur 302001</div>
<div>GSTIN: 08AABCS1234F1Z5</div><hr>
<table style="width:100%;font-size:15px"><tr><td><b>TAX INVOICE</b></td><td style="text-align:right">
Invoice No: SWP/2025/0312<br>Date: 18-03-2025</td></tr></table>
<p>Bill to: Experiential Events Pvt Ltd, Mumbai<br>Event: Product Launch, Heritage Hotel, Jaipur</p>
<table border="1" cellspacing="0" cellpadding="6" style="width:100%;font-size:15px;border-collapse:collapse">
<tr><th>Description</th><th>Days</th><th>Rate (Rs)</th><th>Amount (Rs)</th></tr>
<tr><td>Sound system with 2 technicians</td><td>2</td><td>55,000</td><td>1,10,000</td></tr>
<tr><td colspan="3" style="text-align:right">Subtotal</td><td>1,10,000</td></tr>
<tr><td colspan="3" style="text-align:right">IGST 18%</td><td>19,800</td></tr>
<tr><td colspan="3" style="text-align:right"><b>Total</b></td><td><b>1,29,800</b></td></tr></table>
<p style="font-size:13px">Negotiated rate for full rehearsal booking. Payment within 30 days of the event.</p>
</body></html>"""


def make_scan(out: Path) -> None:
    clean = HERE / "invoice_clean.png"
    with sync_playwright() as p:
        b = p.chromium.launch()
        page = b.new_page(viewport={"width": 880, "height": 760})
        page.set_content(INVOICE_HTML)
        page.screenshot(path=str(clean), full_page=True)
        b.close()
    random.seed(7)
    img = Image.open(clean).convert("L")
    img = img.resize((int(img.width * 0.8), int(img.height * 0.8)))      # lower resolution
    img = img.rotate(1.4, expand=True, fillcolor=235)                     # slightly crooked
    img = img.filter(ImageFilter.GaussianBlur(0.9))                       # soft focus
    px = img.load()
    for _ in range(img.width * img.height // 25):                         # speckle noise
        x, y = random.randrange(img.width), random.randrange(img.height)
        px[x, y] = max(0, min(255, px[x, y] + random.randint(-90, 90)))
    img = img.point(lambda v: int(30 + v * 0.82))                         # grey paper, faded ink
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=35)                                     # heavy compression
    Image.open(buf).save(out)


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s.lower().replace("’", "'")).strip()


def run(engine: str, scan: Path) -> tuple[str, float]:
    started = time.monotonic()
    extra = ["--tessdata-path", "/usr/share/tesseract-ocr/5/tessdata"] if engine == "tesseract" else []
    out = subprocess.run(["lit", "parse", str(scan), "--ocr-backend", engine, "--quiet", *extra],
                         capture_output=True, text=True, check=True).stdout
    return out, time.monotonic() - started


def main() -> None:
    scan = HERE / "invoice_scan.jpg"
    make_scan(scan)
    rows, texts = [], {}
    for engine in ("tesseract", "ocria-nano"):
        text, secs = run(engine, scan)
        texts[engine] = text
        (HERE / f"output_{engine}.txt").write_text(text, encoding="utf-8")
        found = {name: norm(value) in norm(text) for name, value in FIELDS.items()}
        rows.append((engine, found, secs))
    md = ["# OCR test: OCRia-nano vs Tesseract on a scanned vendor invoice", "",
          "Input: `invoice_scan.jpg`, a fictional invoice rendered and then degraded like a phone scan "
          "(rotation 1.4°, blur, speckle noise, faded ink, JPEG quality 35). Both engines ran through "
          "LiteParse (`lit parse --ocr-backend ...`) on the same 2-core CPU.", "",
          "| Field | Expected | Tesseract | OCRia-nano |", "|---|---|---|---|"]
    for name, value in FIELDS.items():
        md.append(f"| {name} | {value} | {'yes' if rows[0][1][name] else 'no'} | {'yes' if rows[1][1][name] else 'no'} |")
    md += ["", "| Engine | Fields read exactly (of 10) | Seconds |", "|---|---|---|"]
    for engine, found, secs in rows:
        md.append(f"| {engine} | {sum(found.values())} | {secs:.1f} |")
    md += ["", "Raw outputs: `output_tesseract.txt`, `output_ocria-nano.txt`. A field counts only if its exact "
           "text (ignoring case and spacing) appears in the output."]
    (HERE / "RESULTS.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    print("\n".join(md))


if __name__ == "__main__":
    main()
