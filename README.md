# Company Memory: a small knowledge assistant (Part D)

It answers questions **only** from the five sample documents in `data/docs/`, names the document behind every answer, and says "not found" instead of guessing.

## Run it (4 steps)

1. `pip install -r requirements.txt` (Python 3.10+)
2. `cp .env.example .env` and paste a free Gemini key from https://aistudio.google.com/apikey
3. `python -m kb eval` runs the brief's 6 test questions and the stretch brief, and writes the answers to `results/answers_gemini.md`
4. `streamlit run app.py`, then open http://localhost:8501 for the chat screen. Single questions also work: `python -m kb ask "your question"`

Tests (no key needed): `python -m pytest -q` (17 tests; a fake model stands in for Gemini)

## How it works

```
question → search the 5 documents (BM25) → top 5 passages → Gemini (must quote its source)
         → code checks 1: every quote really is in a passage
         → code checks 2: every number in the answer is in a cited passage
         → answer + sources (+ "confirm before quoting" if the source is over a year old), or "not found"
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
- **Code checks the numbers in the answer too.** Every number Gemini writes (a rate, a guest count, a date) must appear in a source it cited, or in the question. Otherwise the answer is withheld. This stops a real quote being paired with a wrong figure.
- **Old figures get a warning.** If the newest source behind an amount is over a year old, the answer says to confirm with the vendor before quoting it (policies are exempt; they stay valid until replaced).
- **Dates are given to the model.** For Q5, the 2024 rate sheet says ₹45,000/day, but a 2025 recap says ₹52,000 from April 2025. The model is told the newest dated figure wins and to mention the old one.
- **Keyword search for 5 documents.** It is exact on names, cities and amounts and easy to explain. At thousands of files I'd add meaning-based search.

## Limits (honest)

- Five Markdown files only. Real PDFs, decks, spreadsheets and scans need a reading step first.
- Keyword search misses questions phrased with words the documents don't use.
- The checks prove the words and numbers exist in our documents, not that the conclusion drawn from them is right (e.g. a real quote trimmed so a "No" at the start is lost). That's why the answer shows the quote for the reader to see, and why the test questions are checked against known facts.
- Gemini's free tier sometimes answers "503 overloaded". The code retries, and `python -m kb eval` waits 20 seconds and tries once more.

## Bugs found by testing and review

1. **Rate-sheet rows carried the whole sheet's tags,** so searching for one vendor brought back every row and Q5's newer rate (in the Jaipur recap) was pushed out. Fix: rows are searched on their own text; only industry and event-type tags are added. Test: `test_q5_search_finds_both_the_old_and_the_new_rate`.
2. **The quote check could let a changed number through** (its 90% "close enough" match could accept ₹50,000 for ₹55,000), found when reviewing the code. Fix: every number in a quote must be in the source. Test: `test_a_quote_with_a_changed_number_is_rejected`.
3. **Q2 left out the ₹50,000 Finance Controller rule** in an early live run. Caught by the check in `eval/golden.json`. Fix: a prompt rule to include every condition, limit and approval.
4. **Gemini renamed "quote" to "cs_quote"** in one live run, so nothing could be checked and Q3 became "not found" (safe, but wrong). Fix: Gemini is given the exact reply format (a JSON schema).
5. **Gemini sometimes wrote "‣" instead of "₹"** in a quote. That one wrong symbol made a real quote fail the check, so Q2 came back "not found" in 2 of 6 repeated runs (my earlier test runs had happened to miss it). Found by testing a fresh install. Fix: the quote check compares words and numbers and ignores symbols, and the stray symbol is shown as ₹. Test: `test_a_wrong_currency_symbol_does_not_break_a_real_quote`. After the fix: Q2 correct 8 of 8 times, and all six questions 18 of 18 (three runs each).

## Also in this repo

`experiments/ocr/` is the small OCR test from Part C (reading a bad invoice scan); its README has the two commands to re-run it.

## Mobile version (branch `mobile`)

`mobile_app.py` is a phone-friendly version with a passcode and an **Add a document** tab: upload a PDF or a photo, and ask questions about it with the same sources and checks. Text PDFs are read directly; scans and photos are transcribed by Gemini.

Run it: `streamlit run mobile_app.py` with `GEMINI_API_KEY` and `APP_PASSCODE` set (in `.env`, or in Streamlit Cloud's Secrets).
