"""Question -> find passages -> ask Gemini -> check its quotes -> answer with sources.

The key idea: the model must quote the exact sentence it used, and CODE (not the model)
checks that the quote really is in a passage we retrieved. If it isn't, the citation is
thrown away, and an answer with no checked citation becomes "not found". So the model
can't make up a source or a number.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from difflib import SequenceMatcher

from .ingest import Chunk, build_chunks
from .retrieve import BM25Index

NOT_FOUND = "I couldn't find this in our documents, so I won't guess."

SYSTEM_PROMPT = """You are the internal knowledge assistant of an experiential events company.
Answer ONLY from the SOURCES given. Never use outside knowledge, never estimate, never invent vendors, rates or names.

Rules:
1. Back every fact with a citation: the source id and a word-for-word quote copied from that source.
2. If the sources don't contain the answer, set status to "not_found". If they answer only part, use "partial" and say what is missing.
3. Sources carry dates. If two sources disagree (for example an old rate sheet and a newer recap), give the NEWEST figure as the current one and mention the older figure and its date.
4. For "best" or "cheapest" questions, never pick a winner the sources don't support. If the sources show only one option or a rating, report exactly that and say no comparison is possible (status "partial"); if nothing relevant, "not_found".
5. For policy questions, include every condition, limit and approval that applies.
6. Be brief and practical. Amounts in ₹ as written in the source.

Reply with JSON only:
{"status": "answered" | "partial" | "not_found",
 "answer": "text for the user",
 "citations": [{"chunk_id": "DOC-3#1", "quote": "exact words from that source"}]}"""


# The exact shape Gemini must reply in. Found in testing: without it, Gemini once renamed
# "quote" to "cs_quote", so no quote could be checked and a good answer became "not found".
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "status": {"type": "string", "enum": ["answered", "partial", "not_found"]},
        "answer": {"type": "string"},
        "citations": {"type": "array", "items": {"type": "object", "properties": {
            "chunk_id": {"type": "string"}, "quote": {"type": "string"}}, "required": ["chunk_id", "quote"]}},
    },
    "required": ["status", "answer", "citations"],
}


@dataclass
class Answer:
    question: str
    status: str
    text: str
    sources: list[tuple[str, str]] = field(default_factory=list)   # (doc_id, title)
    quotes: list[str] = field(default_factory=list)

    def render(self) -> str:
        out = [self.text]
        if self.sources:
            out.append("\nSources:")
            out += [f"  - [{d}] {t}" for d, t in dict.fromkeys(self.sources)]
        return "\n".join(out)


def build_context(hits: list[tuple[Chunk, float]]) -> str:
    return "\n\n".join(f"[{c.chunk_id}] {c.title} | dated: {c.effective_date}\n{c.text}" for c, _ in hits)


def parse_json(raw: str) -> dict | None:
    start, end = raw.find("{"), raw.rfind("}")
    try:
        data = json.loads(raw[start:end + 1])
        return data if isinstance(data, dict) else None
    except (json.JSONDecodeError, ValueError):
        return None


def _norm(s: str) -> str:
    s = s.lower().replace("’", "'").replace("–", "-").replace("—", "-")
    return re.sub(r"\s+", " ", re.sub(r"[|*`\"]", " ", s)).strip()


def quote_in_text(quote: str, text: str) -> bool:
    """Is this quote really in the source? Allows tiny copy differences, never a changed number."""
    q, t = _norm(quote), _norm(text)
    if len(q) < 4:
        return False
    numbers = lambda s: {n.replace(",", "") for n in re.findall(r"\d[\d,]*", s)}
    if not numbers(q) <= numbers(t):           # every number in the quote must be in the source
        return False
    if q in t:
        return True
    match = SequenceMatcher(None, t, q, autojunk=False).find_longest_match(0, len(t), 0, len(q))
    return match.size / len(q) >= 0.9          # e.g. a dropped comma or a curly quote


class Assistant:
    def __init__(self, llm, chunks: list[Chunk] | None = None, top_k: int = 5):
        self.llm = llm
        self.chunks = chunks if chunks is not None else build_chunks()
        self.index = BM25Index(self.chunks)
        self.top_k = top_k

    def ask(self, question: str, filters: dict[str, str] | None = None) -> Answer:
        hits = self.index.search(question, k=self.top_k, filters=filters)
        if not hits:                           # no document shares a word with the question
            return Answer(question, "not_found", NOT_FOUND)

        prompt = f"SOURCES:\n{build_context(hits)}\n\nQUESTION: {question}"
        data = parse_json(self.llm.complete(SYSTEM_PROMPT, prompt, schema=ANSWER_SCHEMA))
        if data is None:
            return Answer(question, "not_found", "The model's reply could not be read. Please try again.")

        retrieved = {c.chunk_id: c for c, _ in hits}
        sources, quotes = [], []
        for item in data.get("citations") or []:
            chunk = retrieved.get(str(item.get("chunk_id", "")).strip()) if isinstance(item, dict) else None
            if chunk and quote_in_text(str(item.get("quote", "")), chunk.text):   # the check, in code
                sources.append((chunk.doc_id, chunk.title))
                quotes.append(item["quote"])

        status = str(data.get("status", "")).lower().strip()
        if status not in ("answered", "partial") or not sources:
            return Answer(question, "not_found", NOT_FOUND)        # our wording, never the model's
        return Answer(question, status, str(data.get("answer", "")).strip(), sources, quotes)


def make_assistant() -> Assistant:
    from .llm import get_llm
    return Assistant(get_llm())
