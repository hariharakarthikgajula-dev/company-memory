# OCR test: OCRia-nano vs Tesseract on a scanned vendor invoice

Input: `invoice_scan.jpg`, a fictional invoice rendered and then degraded like a phone scan (rotation 1.4°, blur, speckle noise, faded ink, JPEG quality 35). Both engines ran through LiteParse (`lit parse --ocr-backend ...`) on the same 2-core CPU.

| Field | Expected | Tesseract | OCRia-nano |
|---|---|---|---|
| vendor name | SoundWave Pro | no | yes |
| GST number | 08AABCS1234F1Z5 | no | no |
| invoice number | SWP/2025/0312 | no | no |
| invoice date | 18-03-2025 | no | yes |
| event | Product Launch | no | yes |
| line item | Sound system with 2 technicians | no | yes |
| day rate | 55,000 | no | no |
| days | 2 | yes | yes |
| subtotal | 1,10,000 | no | yes |
| total incl. GST | 1,29,800 | no | yes |

| Engine | Fields read exactly (of 10) | Seconds |
|---|---|---|
| tesseract | 1 | 0.2 |
| ocria-nano | 7 | 0.6 |

Raw outputs: `output_tesseract.txt`, `output_ocria-nano.txt`. A field counts only if its exact text (ignoring case and spacing) appears in the output.
