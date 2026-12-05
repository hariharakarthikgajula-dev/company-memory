"""The one LLM call: Google Gemini, through its OpenAI-compatible endpoint.

Put your key in a .env file (GEMINI_API_KEY=...). The .env file is git-ignored.
"""
from __future__ import annotations

import os

from dotenv import load_dotenv
from openai import OpenAI

load_dotenv()

GEMINI_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/openai/"
DEFAULT_MODEL = "gemini-3.5-flash-lite"   # gemini-2.5-flash is deprecated (Dec 2026)


class GeminiLLM:
    def __init__(self, api_key: str, model: str = DEFAULT_MODEL):
        # retry a few times on temporary errors (we hit a "503 overloaded" from Gemini in testing),
        # and give up after 60 seconds instead of hanging
        self.client = OpenAI(api_key=api_key, base_url=GEMINI_BASE_URL, max_retries=4, timeout=60)
        self.model = model
        self.name = f"gemini:{model}"

    def complete(self, system: str, user: str, schema: dict | None = None) -> str:
        # With a schema, Gemini must fill in exactly these fields (no renamed or missing keys).
        fmt = ({"type": "json_schema", "json_schema": {"name": "reply", "schema": schema}}
               if schema else {"type": "json_object"})
        resp = self.client.chat.completions.create(
            model=self.model,
            temperature=0,                              # same question, same answer
            response_format=fmt,
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user}],
        )
        return resp.choices[0].message.content or ""


def get_llm() -> GeminiLLM:
    key = os.getenv("GEMINI_API_KEY")
    if not key:
        raise RuntimeError("No API key. Copy .env.example to .env and set GEMINI_API_KEY "
                           "(free key: https://aistudio.google.com/apikey).")
    return GeminiLLM(key, os.getenv("LLM_MODEL") or DEFAULT_MODEL)
