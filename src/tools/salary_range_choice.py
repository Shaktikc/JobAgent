"""Task 36: answer a salary-range choice question from the stored salary + $10k.

When an Easy Apply question asks for the applicant's salary expectation and its
control is a choice list of salary ranges (``$50,000 - $60,000``, …,
``$175,000+``), the answer is computed deterministically — no LLM call:

1. find the stored ("ground") salary figure in ``data/answers.json``;
2. add :data:`SALARY_RANGE_UPLIFT` (``120,000`` → ``130,000``);
3. pick the option whose range contains that target
   (``130,000`` → ``$120,000 - $140,000``).

A target on a shared boundary picks the higher range (the one that starts at the
target). A target outside every range, or in a gap between ranges, picks the
nearest range (ties go to the higher one). When the options are not salary
ranges or no stored salary figure exists, nothing is decided and the normal
store → Task 5 path runs unchanged. The chosen range is never written back to the
store: the stored figure stays the single source of truth.
"""

from __future__ import annotations

import math
import re

from src.tools.answers import normalize_question
from src.tools.forms import answers_match, is_prompt_answer
from src.tools.llm_answers import AnswerChooser, QuestionDecision

SALARY_RANGE_UPLIFT = 10_000

# The smallest figure treated as an annual salary; smaller numbers are hourly or
# daily rates (or "120" meaning 120k), which this rule never guesses about.
_MIN_ANNUAL = 1_000
_MIN_RANGE_OPTIONS = 2

_SALARY_WORDS = re.compile(
    r"\b(salary|salaries|compensation|remuneration|pay|package|ctc)\b", re.I
)
_RATE_WORDS = re.compile(r"\b(hour|hourly|per day|daily|day rate|weekly|per week)\b", re.I)
_EXPECTATION_WORDS = re.compile(r"\b(expect\w*|accept\w*|desired|looking for|seeking)\b", re.I)
_CURRENT_WORDS = re.compile(r"\b(current|currently|present|previous|last)\b", re.I)

_PERCENT = re.compile(r"\d+(?:\.\d+)?\s*%")
_NUMBER = re.compile(r"(\d{1,3}(?:[,\s]\d{3})+|\d+(?:\.\d+)?)\s*([kKmM](?![a-zA-Z]))?")
_OPEN_UPPER = re.compile(
    r"(\+|\band (above|over|more|up)\b|\b(more than|above|over|greater than|at least|"
    r"from|minimum|min)\b|>)",
    re.I,
)
_OPEN_LOWER = re.compile(
    r"(\b(under|less than|below|up to|upto|maximum|max|lower than)\b|<)", re.I
)


def looks_like_salary_question(question: str) -> bool:
    """True for a salary / pay / package question (never an hourly or daily rate)."""
    text = question or ""
    return bool(_SALARY_WORDS.search(text)) and not _RATE_WORDS.search(text)


def _numbers(text: str) -> list[float]:
    """Every money figure in ``text`` with ``k``/``m`` applied (percentages dropped)."""
    cleaned = _PERCENT.sub(" ", text or "")
    figures: list[tuple[float, str]] = []
    for digits, suffix in _NUMBER.findall(cleaned):
        value = float(re.sub(r"[,\s]", "", digits))
        figures.append((value, (suffix or "").lower()))
    # "120 - 140k": a bare small number shares its partner's multiplier.
    shared = next((suffix for _, suffix in figures if suffix), "")
    result = []
    for value, suffix in figures:
        suffix = suffix or (shared if value < _MIN_ANNUAL else "")
        result.append(value * {"k": 1_000, "m": 1_000_000}.get(suffix, 1))
    return result


def parse_salary_figure(text: str) -> float | None:
    """Parse a single stored salary figure (``120,000``, ``$120k``, ``120000``)."""
    numbers = _numbers(text)
    if len(numbers) != 1 or numbers[0] < _MIN_ANNUAL:
        return None
    return numbers[0]


def parse_salary_range(option: str) -> tuple[float, float] | None:
    """Parse one option into ``(low, high)``; ``None`` when it is not a salary range."""
    text = (option or "").strip()
    if not text or is_prompt_answer(text):
        return None
    numbers = _numbers(text)
    if not numbers or any(number < _MIN_ANNUAL for number in numbers[:2]):
        return None
    if len(numbers) >= 2:
        low, high = sorted(numbers[:2])
        return low, high
    figure = numbers[0]
    if _OPEN_LOWER.search(text):
        return 0.0, figure
    if _OPEN_UPPER.search(text):
        return figure, math.inf
    return figure, figure


def choose_salary_option(target: float, options: list[str]) -> str | None:
    """Pick the option whose range fits ``target`` (see the module rules)."""
    ranges = [
        (option, parsed)
        for option in options
        if (parsed := parse_salary_range(option)) is not None
    ]
    if len(ranges) < _MIN_RANGE_OPTIONS:
        return None
    containing = [item for item in ranges if item[1][0] <= target <= item[1][1]]
    if containing:
        # A shared boundary sits in two ranges: take the higher (larger low).
        return max(containing, key=lambda item: item[1][0])[0]

    def distance(item):
        low, high = item[1]
        gap = low - target if target < low else target - high
        return gap, -low  # nearest first; a tie goes to the higher range

    return min(ranges, key=distance)[0]


def find_stored_salary(question: str, answers: dict[str, str]) -> tuple[str, float] | None:
    """Return ``(key, figure)`` for the stored salary to use, or ``None``.

    The exact entry for this question wins; then a stored salary *expectation*
    (``what base salary would you accept …``); then any other salary entry that is
    not about the current/previous salary. Later entries beat earlier ones.
    """
    exact_key = normalize_question(question)
    exact = parse_salary_figure(str(answers.get(exact_key) or ""))
    if exact is not None:
        return exact_key, exact
    expectation: tuple[str, float] | None = None
    other: tuple[str, float] | None = None
    for key, value in answers.items():
        if not looks_like_salary_question(key) or _CURRENT_WORDS.search(key):
            continue
        figure = parse_salary_figure(str(value))
        if figure is None:
            continue
        if _EXPECTATION_WORDS.search(key):
            expectation = (key, figure)
        else:
            other = (key, figure)
    return expectation or other


def _format_money(value: float) -> str:
    return f"{value:,.0f}"


def salary_range_decision(
    question: str, options: list[str], answers: dict[str, str]
) -> QuestionDecision | None:
    """Decide a salary-range choice question, or ``None`` to use the normal path.

    ``None`` is returned when the question is not about salary, the options are
    not salary ranges, no stored salary figure exists, or the human's exact stored
    answer for this question already names one of the options (it always wins).
    """
    if not options or not looks_like_salary_question(question):
        return None
    exact = str(answers.get(normalize_question(question)) or "").strip()
    if exact and any(not is_prompt_answer(o) and answers_match(o, exact) for o in options):
        return None
    stored = find_stored_salary(question, answers)
    if stored is None:
        return None
    key, figure = stored
    target = figure + SALARY_RANGE_UPLIFT
    option = choose_salary_option(target, list(options))
    if option is None:
        return None
    summary = (
        f"stored salary {_format_money(figure)} + {_format_money(SALARY_RANGE_UPLIFT)}"
        f" = {_format_money(target)}"
    )
    return QuestionDecision(
        question=question,
        category="salary range",
        answer=option,
        matched_key=key,
        rationale=f"Task 36: {summary} fits {option!r}",
        source_keys=[key],
        derived=True,
        source_summary=summary,
    )


class SalaryRangeChooser:
    """Answer salary-range choice questions first, then delegate to ``inner``.

    Used when no job-context chooser wraps the store chooser (no job context or
    no job-context model), so the rule still runs without any LLM configured.
    """

    def __init__(self, inner: AnswerChooser | None, answers: dict[str, str]) -> None:
        self._inner = inner
        self._answers = answers  # live reference: Task 5 writes into it

    async def __call__(
        self, question: str, field_type: str, options: list[str]
    ) -> QuestionDecision:
        decision = salary_range_decision(question, options, self._answers)
        if decision is not None:
            return decision
        if self._inner is None:
            return QuestionDecision(question=question)
        return await self._inner(question, field_type, options)


__all__ = [
    "SALARY_RANGE_UPLIFT",
    "SalaryRangeChooser",
    "choose_salary_option",
    "find_stored_salary",
    "looks_like_salary_question",
    "parse_salary_figure",
    "parse_salary_range",
    "salary_range_decision",
]
