"""Run the brief's 6 test questions and check each answer against facts it must contain.
Writes results/answers_<model>.md. Usage: python -m kb eval
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from .answer import Assistant

ROOT = Path(__file__).resolve().parent.parent


def score(case: dict, ans) -> list[str]:
    """Return the problems found (an empty list means the answer passed)."""
    problems = []
    text = ans.render().replace(",", "").lower()
    if ans.status not in case["allowed_status"]:
        problems.append(f"status {ans.status}, expected {case['allowed_status']}")
    for fact in case.get("must_contain", []):
        options = fact if isinstance(fact, list) else [fact]
        if not any(o.replace(",", "").lower() in text for o in options):
            problems.append(f"missing: {' / '.join(options)}")
    for bad in case.get("must_not_contain", []):
        if bad.replace(",", "").lower() in text:
            problems.append(f"should not say: {bad}")
    for doc in case.get("must_cite", []):
        if doc not in {d for d, _ in ans.sources}:
            problems.append(f"did not cite {doc}")
    return problems


def run(assistant: Assistant) -> int:
    cases = json.loads((ROOT / "eval" / "golden.json").read_text(encoding="utf-8"))
    lines, passed = [], 0
    for i, case in enumerate(cases, 1):
        try:
            ans = assistant.ask(case["question"])
        except Exception as e:                     # one failed call shouldn't lose the whole run
            from .answer import Answer
            ans = Answer(case["question"], "error", f"Error from the model: {e}")
        problems = score(case, ans)
        passed += not problems
        print(f"Q{i}: {'PASS' if not problems else 'FAIL ' + '; '.join(problems)}")
        lines += [f"## Q{i}. {case['question']}", "", "```", ans.render(), "```",
                  f"- Status: `{ans.status}` · Check: {'PASS' if not problems else 'FAIL — ' + '; '.join(problems)}", ""]
    header = [f"# Test run — {datetime.now():%Y-%m-%d %H:%M}", f"Model: `{assistant.llm.name}`", "",
              f"**{passed}/{len(cases)} answers passed the checks**", ""]
    from .pitch import draft_pitch
    brief = ("A pharma company is launching a new diabetes drug and wants a launch event "
             "for 200 doctors in Bengaluru in February.")
    lines += ["---", "## Stretch: pitch outline", "", draft_pitch(assistant, brief)]
    out = ROOT / "results" / f"answers_{assistant.llm.name.split(':')[0]}.md"
    out.write_text("\n".join(header + lines), encoding="utf-8")
    print(f"\n{passed}/{len(cases)} passed. Answers written to {out}")
    return passed
