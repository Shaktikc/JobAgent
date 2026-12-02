"""Task 36: pick the salary-range option from the stored salary + $10k."""

from __future__ import annotations

import pytest

from src.configuration import LLMSettings, Settings
from src.state import FormField, JobAnswerContext
from src.tools.answer_second_look import SelectLabels
from src.tools.job_context_answers import (
    ContextAwareAnswerChooser,
    build_fill_chooser,
    record_decision,
)
from src.tools.llm_answers import QuestionDecision
from src.tools.salary_range_choice import (
    SALARY_RANGE_UPLIFT,
    SalaryRangeChooser,
    choose_salary_option,
    find_stored_salary,
    looks_like_salary_question,
    parse_salary_figure,
    parse_salary_range,
    salary_range_decision,
)

KORDA_QUESTION = (
    "What are your salary expectations (inclusive of superannuation) for this role:*"
)
KORDA_OPTIONS = [
    "Select an option",
    "$50,000 - $60,000",
    "$60,000 - $70,000",
    "$70,000 - $80,000",
    "$80,000 - $100,000",
    "$100,000 - $120,000",
    "$120,000 - $140,000",
    "$140,000 - $160,000",
    "$160,000 - $175,000",
    "$175,000+",
]
STORE = {"what base salary would you accept for this role": "120,000"}


@pytest.fixture
def settings(tmp_path):
    return Settings(
        llm=LLMSettings(
            api_key="test-secret", model="provider/general",
            answers_model="provider/answers", transport_retries=0,
        ),
        data_dir=tmp_path,
    )


@pytest.fixture
def no_llm_calls(monkeypatch):
    def refuse(**kwargs):  # pragma: no cover - must never be reached
        raise AssertionError("no LLM client expected for a salary range")

    monkeypatch.setattr("openai.AsyncOpenAI", refuse)


def test_uplift_is_ten_thousand():
    assert SALARY_RANGE_UPLIFT == 10_000


def test_korda_question_picks_120_to_140():
    decision = salary_range_decision(KORDA_QUESTION, KORDA_OPTIONS, STORE)
    assert decision is not None and decision.decided
    assert decision.answer == "$120,000 - $140,000"
    assert decision.matched_key == "what base salary would you accept for this role"
    assert decision.derived is True
    assert decision.source_summary == "stored salary 120,000 + 10,000 = 130,000"


def test_korda_select_labels_work_like_plain_options():
    options = SelectLabels(
        [{"text": text, "value": f"v{i}"} for i, text in enumerate(KORDA_OPTIONS)]
    )
    decision = salary_range_decision(KORDA_QUESTION, options, STORE)
    assert decision is not None and decision.answer == "$120,000 - $140,000"


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("$50,000 - $60,000", (50_000, 60_000)),
        ("$120k–$140k", (120_000, 140_000)),
        ("120 - 140k", (120_000, 140_000)),
        ("AUD 120,000 to 140,000", (120_000, 140_000)),
        ("$90K — $110K", (90_000, 110_000)),
        ("$175,000+", (175_000, float("inf"))),
        ("175k and above", (175_000, float("inf"))),
        ("More than $200,000", (200_000, float("inf"))),
        ("Under $50,000", (0, 50_000)),
        ("Less than 60k", (0, 60_000)),
        ("$100,000 - $120,000 (plus 11.5% super)", (100_000, 120_000)),
    ],
)
def test_parse_salary_range_formats(text, expected):
    assert parse_salary_range(text) == expected


@pytest.mark.parametrize(
    "text", ["Select an option", "Negotiable", "Prefer not to say", "$40 - $60", ""]
)
def test_non_ranges_are_ignored(text):
    assert parse_salary_range(text) is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [("120,000", 120_000), ("120000", 120_000), ("$120k", 120_000), ("120K", 120_000)],
)
def test_parse_stored_figure(text, expected):
    assert parse_salary_figure(text) == expected


@pytest.mark.parametrize("text", ["120", "100,000 - 120,000", "negotiable", ""])
def test_unusable_stored_figures(text):
    assert parse_salary_figure(text) is None


def test_shared_boundary_picks_higher_range():
    options = ["$100,000 - $120,000", "$120,000 - $140,000"]
    assert choose_salary_option(120_000, options) == "$120,000 - $140,000"


def test_target_above_every_range_picks_top_option():
    assert choose_salary_option(500_000, KORDA_OPTIONS) == "$175,000+"
    closed = ["$50,000 - $60,000", "$60,000 - $70,000"]
    assert choose_salary_option(500_000, closed) == "$60,000 - $70,000"


def test_target_below_every_range_picks_bottom_option():
    assert choose_salary_option(10_000, KORDA_OPTIONS) == "$50,000 - $60,000"


def test_gap_between_ranges_picks_nearest():
    options = ["$50,000 - $60,000", "$80,000 - $90,000"]
    assert choose_salary_option(75_000, options) == "$80,000 - $90,000"
    assert choose_salary_option(62_000, options) == "$50,000 - $60,000"


def test_under_option_is_used():
    options = ["Under $100,000", "$100,000 - $150,000", "$150,000+"]
    assert choose_salary_option(90_000, options) == "Under $100,000"


def test_unparseable_options_fall_back():
    assert salary_range_decision(KORDA_QUESTION, ["Yes", "No"], STORE) is None
    assert salary_range_decision(KORDA_QUESTION, ["Select an option", "$100,000+"], STORE) is None


def test_missing_stored_salary_falls_back():
    assert salary_range_decision(KORDA_QUESTION, KORDA_OPTIONS, {}) is None
    assert salary_range_decision(KORDA_QUESTION, KORDA_OPTIONS, {"phone": "0400"}) is None


def test_free_text_salary_field_is_unchanged():
    assert salary_range_decision(KORDA_QUESTION, [], STORE) is None


def test_non_salary_question_is_ignored():
    assert salary_range_decision("How many employees?", KORDA_OPTIONS, STORE) is None
    assert not looks_like_salary_question("What is your hourly pay rate?")
    assert looks_like_salary_question(KORDA_QUESTION)


def test_exact_answer_that_names_an_option_wins():
    store = dict(STORE)
    store["what are your salary expectations (inclusive of superannuation) for this role"] = (
        "$140,000 - $160,000"
    )
    assert salary_range_decision(KORDA_QUESTION, KORDA_OPTIONS, store) is None


def test_exact_numeric_answer_is_the_preferred_figure():
    store = dict(STORE)
    key = "what are your salary expectations (inclusive of superannuation) for this role"
    store[key] = "150,000"
    assert find_stored_salary(KORDA_QUESTION, store) == (key, 150_000)
    decision = salary_range_decision(KORDA_QUESTION, KORDA_OPTIONS, store)
    assert decision.answer == "$160,000 - $175,000"


def test_current_salary_and_hourly_rate_are_not_used():
    store = {"what is your current salary": "90,000", "expected hourly pay": "80"}
    assert find_stored_salary(KORDA_QUESTION, store) is None


def test_expectation_entry_beats_other_salary_entry():
    store = {"salary": "70,000", "what base salary would you accept for this role": "120,000"}
    assert find_stored_salary("Expected salary range?", store)[1] == 120_000


async def test_radio_group_salary_ranges():
    chooser = SalaryRangeChooser(None, STORE)
    options = ["$100k - $125k", "$125k - $150k", "$150k+"]
    decision = await chooser("Expected annual salary package?", "radio", options)
    assert decision.answer == "$125k - $150k"


async def test_wrapper_delegates_other_questions():
    calls = []

    async def inner(question, field_type, options):
        calls.append(question)
        return QuestionDecision(question=question, answer="Yes")

    chooser = SalaryRangeChooser(inner, STORE)
    assert (await chooser("Do you have AI experience?", "radio", ["Yes", "No"])).answer == "Yes"
    assert calls == ["Do you have AI experience?"]
    assert not (await SalaryRangeChooser(None, STORE)("Phone?", "text", [])).decided


async def test_salary_rule_runs_without_any_llm(settings, no_llm_calls):
    settings.llm.model = None
    settings.llm.answers_model = None
    chooser = build_fill_chooser(settings, STORE, None)
    assert isinstance(chooser, SalaryRangeChooser)
    decision = await chooser(KORDA_QUESTION, "select", KORDA_OPTIONS)
    assert decision.answer == "$120,000 - $140,000"


async def test_context_chooser_answers_salary_before_any_llm(settings, no_llm_calls):
    store_calls = []

    async def store(question, field_type, options):
        store_calls.append(question)
        return QuestionDecision(question=question)

    chooser = ContextAwareAnswerChooser(JobAnswerContext(), settings.llm, dict(STORE), store)
    decision = await chooser(KORDA_QUESTION, "select", KORDA_OPTIONS)
    assert decision.answer == "$120,000 - $140,000"
    assert store_calls == []


def test_record_decision_keeps_store_provenance():
    record = FormField(question=KORDA_QUESTION)
    record_decision(record, salary_range_decision(KORDA_QUESTION, KORDA_OPTIONS, STORE))
    assert record.question_type == "salary range"
    assert record.derived is True
    assert record.source_keys == ["what base salary would you accept for this role"]
    assert record.job_specific is False and record.answer_source == ""


def test_store_is_not_modified():
    store = dict(STORE)
    salary_range_decision(KORDA_QUESTION, KORDA_OPTIONS, store)
    assert store == STORE


async def test_fill_chooser_with_context_answers_salary_without_llm(settings, no_llm_calls):
    chooser = build_fill_chooser(settings, dict(STORE), JobAnswerContext())
    assert isinstance(chooser, ContextAwareAnswerChooser)
    decision = await chooser(KORDA_QUESTION, "select", KORDA_OPTIONS)
    assert decision.answer == "$120,000 - $140,000"
