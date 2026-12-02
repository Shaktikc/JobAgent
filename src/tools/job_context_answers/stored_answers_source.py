"""Task 35: the applicant's own stored answers as a third job-context source.

Only human-confirmed entries that describe the applicant in their own voice are
selected (an "About me" / summary / cover letter, or an earlier motivation / fit
answer). Factual entries such as notice period or salary are never selected, and
the current company and role always come from the job description, never from a
stored answer written for another employer.
"""

from __future__ import annotations

import re

from src.state import JobAnswerContext
from src.tools.job_context_answers.filters import looks_non_job_specific

MAX_STORED_ANSWERS = 8
MAX_STORED_ANSWER_CHARS = 1500

_RELEVANT_KEY_PATTERNS = (
    re.compile(
        r"\b(about me|about you|about yourself|summary|headline|cover letter|"
        r"introduce yourself)\b",
        re.I,
    ),
    re.compile(r"\bmotivat\w*\b", re.I),
    re.compile(r"\battract\w*\b", re.I),
    re.compile(r"\b(great|good|ideal|strong|right) (candidate|fit)\b", re.I),
    re.compile(r"\bwhat (do|can|would) you bring\b", re.I),
    re.compile(r"\bwhy (do you want|should we hire|are you interested)\b", re.I),
    re.compile(r"\binterested in (working|joining|this|the)\b", re.I),
    re.compile(r"\balign\w*\b", re.I),
    re.compile(r"\b(values|culture|mission)\b", re.I),
)


def is_relevant_stored_key(key: str) -> bool:
    """True for a stored question whose answer speaks about the applicant."""
    text = key or ""
    if looks_non_job_specific(text):
        return False
    return any(pattern.search(text) for pattern in _RELEVANT_KEY_PATTERNS)


def relevant_stored_answers(answers: dict[str, str] | None) -> dict[str, str]:
    """Pick at most :data:`MAX_STORED_ANSWERS` relevant, non-empty stored answers."""
    selected: dict[str, str] = {}
    for key, value in (answers or {}).items():
        answer = " ".join(str(value or "").split())
        if not answer or not is_relevant_stored_key(str(key)):
            continue
        if len(answer) > MAX_STORED_ANSWER_CHARS:
            answer = answer[:MAX_STORED_ANSWER_CHARS] + "...[truncated]"
        selected[str(key)] = answer
        if len(selected) >= MAX_STORED_ANSWERS:
            break
    return selected


def with_stored_answers(
    context: JobAnswerContext, answers: dict[str, str] | None
) -> JobAnswerContext:
    """Return a copy of ``context`` carrying the relevant stored answers."""
    return context.model_copy(update={"stored_answers": relevant_stored_answers(answers)})


__all__ = [
    "MAX_STORED_ANSWERS",
    "is_relevant_stored_key",
    "relevant_stored_answers",
    "with_stored_answers",
]
