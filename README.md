# Company Memory: a small knowledge assistant (Part D)

It answers questions **only** from the five sample documents in `data/docs/`, names the document behind every answer, and says "not found" instead of guessing.

## Run it (4 steps)

1. `pip install -r requirements.txt` (Python 3.10+)
2. `cp .env.example .env` and paste a free Gemini key from https://aistudio.google.com/apikey
3. `python -m kb eval` runs the brief's 6 test questions and the stretch brief, and writes the answers to `results/answers_gemini.md`
4. `streamlit run app.py` opens a chat screen. Single questions also work: `python -m kb ask "your question"`

Tests (no key needed): `python -m pytest -q`

## How it works

```
question → search the 5 documents (BM25) → top 5 passages → Gemini (must quote its source)
         → code checks every quote really is in a passage → answer + sources, or "not found"
```

| File | What it does |
|---|---|
| `kb/ingest.py` | Reads each document and the tags at its top (city, industry, event type, date). Splits it into passages; each rate-sheet row stays whole. |
| `kb/retrieve.py` | BM25 keyword search, plus a small list of synonyms and filters by tag. |
| `kb/llm.py` | The Gemini call. Gemini must reply in a fixed format (a JSON schema). |
| `kb/answer.py` | The prompt, the quote check and the "not found" rule. |
| `kb/evaluate.py` + `eval/golden.json` | Checks each test answer for the facts it must contain (e.g. Q1 must say ₹55,000 and cite DOC-3). |
| `kb/pitch.py` | Stretch goal: client brief → pitch outline built from past events. |
| `app.py` | The chat screen. |

## Key decisions

- **Code checks the quotes, not the model.** Gemini must quote the sentence it used. If that sentence (and every number in it) isn't in a passage we retrieved, the citation is dropped. An answer with no checked citation becomes "not found".
- **Dates are given to the model.** For Q5, the 2024 rate sheet says ₹45,000/day, but a 2025 recap says ₹52,000 from April 2025. The model is told the newest dated figure wins and to mention the old one.
- **Keyword search for 5 documents.** It is exact on names, cities and amounts and easy to explain. At thousands of files I'd add meaning-based search.

## Limits (honest)

- Five Markdown files only. Real PDFs, decks, spreadsheets and scans need a reading step first.
- Keyword search misses questions phrased with words the documents don't use.
- The quote check stops made-up sources, but not a real quote used to reach a wrong conclusion. That's why the test questions are checked against known facts.

## Also in this repo

`experiments/ocr/` is the small OCR test from Part C (reading a bad invoice scan); its README has the two commands to re-run it.
