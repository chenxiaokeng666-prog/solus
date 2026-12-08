"""Rolling-summary guards, in code (the small free model drifts):

- PROMPT keeps names, numbers, dates, codes and ids word for word, and
  forbids plans: promises live only in the commitments ledger.
- enforce_verbatim puts back any code or number the model dropped.
- strip_plans removes next-step / to-do lines a summarizer invented.
"""

from __future__ import annotations

import re

PROMPT = (
    "Update the running summary of a long chat between an owner and his "
    "agent. Keep every name, number, date, code and ID exactly verbatim, "
    "word for word. Keep decisions, preferences and what was done. Write "
    "only what actually happened in the messages. Do not add next steps, "
    "to-dos, plans or pending items; do not guess. Plain text, no "
    "markdown, under 250 words.")

_TOKEN = re.compile(r"(?<![\w])(?=[\w\-./:@]*\d)[\w\-./:@]{4,40}(?![\w])")
_PLAN_HEAD = re.compile(
    r"^\s*[-*]?\s*(?:next steps?|to-?dos?|action items?|open items?|"
    r"pending(?: items?| tasks?| asks?)?|follow-?ups?|plans?)\s*[:\-]",
    re.I)
_PLAN_MID = re.compile(
    r"\b(?:next steps?|to-?dos?|action items?|open items?|pending "
    r"(?:items?|tasks?|asks?))\s*[:\-][^.\n]*\.?", re.I)


def keep_tokens(text: str, limit: int = 40) -> list:
    """Digit-bearing tokens (codes, ids, dates, amounts), in order."""
    from .tools import looks_secret
    seen, out = set(), []
    for m in _TOKEN.finditer(text or ""):
        t = m.group(0).strip(".,:;")
        if len(t) < 4 or t in seen or looks_secret(t):
            continue
        seen.add(t)
        out.append(t)
        if len(out) >= limit:
            break
    return out


def enforce_verbatim(new: str, sources: list, cap: int = 12) -> str:
    """Append a line with any source token the new summary lost."""
    have = new or ""
    missing = []
    for src in sources:
        for t in keep_tokens(src):
            if t not in have and t not in missing:
                missing.append(t)
    if not missing:
        return have
    return have.rstrip() + "\nKept exactly: " + ", ".join(missing[-cap:])


def strip_plans(text: str) -> str:
    out = []
    for ln in (text or "").splitlines():
        if _PLAN_HEAD.match(ln):
            continue
        ln = _PLAN_MID.sub("", ln).rstrip()
        out.append(ln)
    return "\n".join(out).strip()
