"""Stretch goal: turn a client brief into a one-page pitch outline using our past events."""
from __future__ import annotations

from .answer import Assistant, build_context, parse_json

PITCH_PROMPT = """You are a pitch strategist at an experiential events company.
Using ONLY the PAST WORK sources, draft a one-page pitch outline for the client brief.
Reuse concrete lessons, formats and vendors from past events and say which source each section draws on.
Don't invent past events, results or vendors. List anything the sources don't cover under open_questions.
Reply with JSON only:
{"title": "...", "sections": [{"heading": "...", "points": ["..."], "draws_on": ["DOC-5"]}], "open_questions": ["..."]}"""


def draft_pitch(assistant: Assistant, brief: str) -> str:
    hits = assistant.index.search(brief, k=8)
    data = parse_json(assistant.llm.complete(PITCH_PROMPT, f"PAST WORK:\n{build_context(hits)}\n\nCLIENT BRIEF: {brief}"))
    if not data:
        return "Could not draft the outline. Please try again."
    retrieved = {c.doc_id for c, _ in hits}
    lines = [f"# {data.get('title', 'Pitch outline')}", f"_Brief: {brief}_", ""]
    for s in data.get("sections") or []:
        refs = [d for d in dict.fromkeys(str(x).split("#")[0] for x in s.get("draws_on") or []) if d in retrieved]
        lines.append(f"## {s.get('heading', '')}" + (f"  (draws on {', '.join(refs)})" if refs else ""))
        lines += [f"- {p}" for p in s.get("points") or []] + [""]
    if data.get("open_questions"):
        lines += ["## Open questions for the client"] + [f"- {q}" for q in data["open_questions"]]
    return "\n".join(lines)
