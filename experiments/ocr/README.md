# Part C test: reading a bad invoice scan

`invoice_scan.jpg` is a fictional vendor invoice, made to look like a poor phone scan (tilted, blurred, faded).
`ocr_compare.py` made that scan and scores both engines; `RESULTS.md` has the scores.

Re-run the comparison yourself in two commands:

```
pip install liteparse
lit parse invoice_scan.jpg --ocr-backend ocria-nano
```

Then compare the output with what the invoice really says (see the table in `RESULTS.md`).
For the classic engine, use `--ocr-backend tesseract` (Tesseract must be installed).
