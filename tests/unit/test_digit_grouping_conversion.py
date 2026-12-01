"""BUG-133: a rejected "120,000" is re-entered as plain digits "120000"."""

import json
from types import SimpleNamespace

import pytest

from src.state import Task4Outcome
from src.tools.linkedin_validation import correction
from src.tools.linkedin_validation.digit_grouping import ungrouped_number
from src.tools.linkedin_validation.type_conversion import conversion_value

SALARY = {
    "question": "What are your salary expectations? (Excluding bonuses and superannuation)*",
    "name": "salary",
    "kind": "input",
    "type": "text",
    "option": "",
    "required": True,
    "marker": "salary",
    "maxlength": 20,
}


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("120,000", "120000"),
        ("12,000", "12000"),
        ("1,200,000", "1200000"),
        ("$120,000", "120000"),
        ("AUD 120,000", "120000"),
        ("120,000.50", "120000.50"),
        ("$120000", "120000"),
    ],
)
def test_formatted_number_becomes_plain_digits(answer, expected):
    assert ungrouped_number(answer) == expected
    assert conversion_value(SALARY, answer) == expected


@pytest.mark.parametrize(
    "answer",
    ["120000", "120k", "120,000-140,000", "12,00", "1,2345", "about 120,000", "120,000 AUD", ""],
)
def test_plain_ambiguous_or_worded_answers_are_not_ungrouped(answer):
    assert ungrouped_number(answer) is None


def test_constraints_still_veto_the_plain_digits():
    assert conversion_value({**SALARY, "maxlength": 5}, "120,000") is None
    assert conversion_value({**SALARY, "type": "number", "max": "100000"}, "120,000") is None
    assert conversion_value({**SALARY, "kind": "select"}, "120,000") is None


async def test_rejected_salary_is_reentered_without_the_comma(monkeypatch):
    field = {**SALARY, "value": "120,000"}
    filled = []

    async def read(*args):
        return True, "Questions", [field], "one"

    async def evaluate(script, value):
        return json.dumps({"type": "text", "maxlength": 20, "fits": True})

    async def marker(*args):
        return SimpleNamespace(evaluate=evaluate)

    async def fill(element, current, answer):
        filled.append(answer)
        return True, ""

    async def choose(*args):
        pytest.fail("A digits-only restatement needs no LLM call")

    monkeypatch.setattr(correction, "_marker_element", marker)
    monkeypatch.setattr("src.tools.linkedin_easy_apply_fill.form_queries.read_form", read)
    monkeypatch.setattr("src.tools.linkedin_easy_apply_fill.field_filling._fill_field", fill)
    outcome = Task4Outcome()
    assert await correction.correct_rejections(
        None,
        [{"question": field["question"], "message": "Invalid input 7/20", "field": field}],
        choose,
        outcome,
        lambda _: None,
    ) == (True, True)
    assert filled == ["120000"]
    audit = outcome.validation.type_conversion_attempts[0]
    assert (audit.direction, audit.attempted, audit.outcome) == ("text_to_number", True, "entered")
