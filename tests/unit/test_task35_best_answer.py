"""Task 35: always answer motivation / fit questions (offline)."""

from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock

import pytest

from src.configuration import LLMSettings, Settings
from src.nodes.fill import _decision_line
from src.state import FormField, JobAnswerContext, JobDescription, Task5Outcome
from src.tools.answers import normalize_question
from src.tools.job_context_answers import (
    ContextAwareAnswerChooser,
    build_context_messages,
    build_fill_chooser,
    describe_context_sources,
    emit_decision,
    looks_job_specific,
    parse_context_reply,
    record_decision,
    validate_context_decision,
)
from src.tools.job_context_answers.best_answer import parse_best_answer, validate_best_answer
from src.tools.job_context_answers.stored_answers_source import (
    relevant_stored_answers,
    with_stored_answers,
)
from src.tools.linkedin_validation.required_answers import AnswerAttempts
from src.tools.llm_answers import QuestionDecision

KORDAMENTHA = (
    "What motivated you to apply to KordaMentha, and how do your skills and "
    "experience align with the role and our firm values?*"
)


# --- Slice 1: the prefilter recognises motivation / fit wording ---------------
@pytest.mark.parametrize(
    "question",
    [
        KORDAMENTHA,
        "What motivates you to apply for this role?",
        "Why did you apply for this position?",
        "What excites you about this opportunity?",
        "How does your experience align with this role?",
        "How do your skills match the requirements?",
        "How do you align with our values?",
        "Tell us how you relate to our company culture.",
        "Why our firm?",
        "What interests you in this role?",
    ],
)
def test_prefilter_recognises_motivation_and_fit_questions(question) -> None:
    assert looks_job_specific(question, "textarea") is True


@pytest.mark.parametrize(
    "question",
    [
        "What are your salary expectations (inclusive of superannuation) for this role?",
        "How much notice are you required to give your current employer?",
        "Where did you hear about this opportunity?",
        "How many years of experience do you have that align with this role?",
        "Are you eligible to work in Australia?",
        "Do you have experience with Python?",
    ],
)
def test_prefilter_still_ignores_factual_questions(question) -> None:
    assert looks_job_specific(question, "textarea") is False


def test_prefilter_never_routes_choice_controls() -> None:
    assert looks_job_specific(KORDAMENTHA, "select") is False
    assert looks_job_specific(KORDAMENTHA, "radio") is False


# --- Slice 2: stored answers are a third source ------------------------------
_JOB = JobDescription(
    title="Manager - Data Analytics and AI",
    company="KordaMentha",
    location="Sydney",
    body="KordaMentha helps clients with forensic data analytics. Our values: integrity.",
)
_RESUME = "AI engineer building retrieval-augmented generation systems in Python."
_ABOUT_ME = "I enjoy turning messy data into decisions that clients trust."
_STORE = {
    "about me": _ABOUT_ME,
    "what attracts you to propeller as an employer": "Propeller's drone mapping.",
    "what is your notice period": "Immediately available",
    "expected salary": "150000",
    "why did you like your old role": "stale prose",
    "cover letter": "",
}


def _context(**update) -> JobAnswerContext:
    return JobAnswerContext(
        job_description=_JOB, resume_path="r.pdf", resume_text=_RESUME
    ).model_copy(update=update)


def test_only_relevant_stored_answers_are_selected() -> None:
    selected = relevant_stored_answers(_STORE)
    assert selected == {
        "about me": _ABOUT_ME,
        "what attracts you to propeller as an employer": "Propeller's drone mapping.",
    }


def test_stored_answers_reach_the_prompt_but_never_the_dump() -> None:
    context = with_stored_answers(_context(), _STORE)
    messages = build_context_messages(KORDAMENTHA, "textarea", [], context)
    system, user = (message["content"] for message in messages)
    assert "STORED ANSWERS" in system and "never mention another company" in system
    assert "Available sources: resume, job_description, answers" in user
    assert _ABOUT_ME in user and "Immediately available" not in user
    assert "stored_answers" not in context.model_dump()
    assert _ABOUT_ME not in repr(context)


def test_grounded_answer_may_cite_stored_answers() -> None:
    context = with_stored_answers(_context(), _STORE)
    decision = QuestionDecision(
        question=KORDAMENTHA,
        answer="I applied to KordaMentha because I enjoy turning messy data into decisions.",
        job_specific=True,
        context_sources=["answers", "job_description"],
        evidence=["turning messy data into decisions", "forensic data analytics"],
    )
    kept = validate_context_decision(decision, context, "textarea")
    assert kept.decided and kept.context_source == "job_description+answers"
    assert describe_context_sources(kept.context_sources) == (
        "the job description + your stored answers"
    )

    forged = decision.model_copy(update={"evidence": ["I led a team of 40"]})
    assert not validate_context_decision(forged, context, "textarea").decided


def test_parse_normalises_the_answers_source() -> None:
    reply = json.dumps(
        {"job_specific": True, "answer": "x", "sources": ["stored answers"], "evidence": ["y"]}
    )
    assert parse_context_reply(reply, "q").context_sources == ["answers"]


# --- Slice 3: the best-answer fallback -----------------------------------------
_BEST = (
    "I applied to KordaMentha because the Manager - Data Analytics and AI role "
    "combines forensic data analytics with AI, and I build retrieval-augmented "
    "generation systems in Python."
)


def _reply(body: dict | str) -> SimpleNamespace:
    content = body if isinstance(body, str) else json.dumps(body)
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


def _miss() -> SimpleNamespace:
    return _reply(
        {"job_specific": True, "answer": "", "sources": [], "evidence": [], "rationale": "none"}
    )


@pytest.fixture
def attempts(tmp_path, monkeypatch):
    settings = Settings(
        data_dir=tmp_path,
        llm=LLMSettings(model="context-model", answers_model="store-model", api_key="k"),
    )
    client = MagicMock()
    client.with_options.return_value = client
    create = AsyncMock()
    client.chat.completions.create = create
    monkeypatch.setattr("openai.AsyncOpenAI", lambda **kwargs: client)
    chooser = build_fill_chooser(settings, dict(_STORE), _context())
    asker = AsyncMock(return_value=None)
    return AnswerAttempts(settings, Task5Outcome(), chooser, asker, None, dict(_STORE)), create


@pytest.mark.parametrize(
    "answer,reason",
    [
        ("", "empty"),
        ("I am excited to join [company] as an engineer.", "placeholder"),
        ("I bring 12 years of AI experience to KordaMentha.", "number"),
        ("I build retrieval-augmented generation systems in Python.", "company"),
        (KORDAMENTHA, "restates"),
        ("x" * 1300, "longer"),
    ],
)
def test_best_answer_light_validation_rejects_unsafe_answers(answer, reason) -> None:
    context = with_stored_answers(_context(), _STORE)
    decision = parse_best_answer(json.dumps({"answer": answer}), KORDAMENTHA, context)
    checked = validate_best_answer(decision, context)
    assert not checked.decided and reason in checked.rationale


def test_best_answer_accepts_a_sensible_answer_and_marks_provenance() -> None:
    context = with_stored_answers(_context(), _STORE)
    decision = parse_best_answer(
        f"Sure: {json.dumps({'answer': _BEST, 'rationale': 'role fit'})}", KORDAMENTHA, context
    )
    checked = validate_best_answer(decision, context)
    assert checked.decided and checked.best_answer and checked.job_specific is True
    assert checked.context_source == "resume+job_description+answers"
    assert checked.rationale == "best answer: role fit"


async def test_motivation_question_gets_the_best_answer_instead_of_the_human(attempts) -> None:
    attempts, create = attempts
    # first pass misses, Task 31's second look misses, then the best answer fills it.
    create.side_effect = [_miss(), _miss(), _reply({"answer": _BEST, "rationale": "fit"})]
    status = SimpleNamespace(lines=[], llm=lambda a, d="": status.lines.append(f"{a} - {d}"))

    decision = await attempts.choose(KORDAMENTHA, "textarea", [])

    assert decision.decided and decision.answer == _BEST and decision.best_answer
    attempts.asker.assert_not_awaited()
    audit = attempts.audit()[0]
    assert audit.second_attempted and audit.best_answer_attempted and audit.best_answer_found
    best_prompt = create.await_args_list[2].kwargs["messages"]
    assert "BEST reasonable answer" in best_prompt[0]["content"]
    assert _ABOUT_ME in best_prompt[1]["content"]
    assert "stale prose" not in best_prompt[1]["content"]

    emit_decision(status, KORDAMENTHA, decision)
    assert "best answer from the job description + your resume + your stored answers" in (
        status.lines[-1]
    )
    field = FormField(question=KORDAMENTHA, value=_BEST)
    record_decision(field, decision)
    assert field.best_answer and "best answer" in _decision_line(field)
    assert not attempts.settings.answers_file.exists()
    assert not attempts.settings.derived_answers_file.exists()


async def test_best_answer_api_error_falls_back_to_the_human(attempts) -> None:
    attempts, create = attempts
    create.side_effect = [_miss(), _miss(), RuntimeError("boom")]
    decision = await attempts.choose(KORDAMENTHA, "textarea", [])
    assert not decision.decided
    assert attempts.audit()[0].best_answer_attempted
    assert "RuntimeError" in attempts.human.notes


@pytest.mark.parametrize(
    "question,kind",
    [
        ("How much notice are you required to give your current employer?", "textarea"),
        ("What are your salary expectations for this role?", "text"),
        (KORDAMENTHA, "select"),
    ],
)
async def test_factual_questions_and_choice_controls_are_never_best_guessed(
    attempts, question, kind
) -> None:
    attempts, create = attempts
    attempts.settings.session.ask_human = False
    create.return_value = _miss()
    decision = await attempts.choose(question, kind, ["A", "B"] if kind == "select" else [])
    assert not decision.decided
    assert not attempts.audit()[0].best_answer_attempted
    for call in create.await_args_list:
        assert "BEST reasonable answer" not in call.kwargs["messages"][0]["content"]


async def test_exact_human_answer_still_wins(attempts) -> None:
    attempts, create = attempts
    attempts.chooser._answers[normalize_question(KORDAMENTHA)] = "My own words."
    decision = await attempts.choose(KORDAMENTHA, "textarea", [])
    assert decision.answer == "My own words."
    create.assert_not_awaited()


# --- The job-context path survives a .env without AUTOJOB_LLM_MODEL ------------
def test_job_context_falls_back_to_the_answers_model_when_general_is_unset(tmp_path) -> None:
    settings = Settings(
        data_dir=tmp_path, llm=LLMSettings(api_key="k", model=None, answers_model="answers-m")
    )
    chooser = build_fill_chooser(settings, {}, _context())
    assert isinstance(chooser, ContextAwareAnswerChooser)
    assert chooser._context_chooser._settings.model == "answers-m"

    settings.llm.model = "general-m"
    chooser = build_fill_chooser(settings, {}, _context())
    assert chooser._context_chooser._settings.model == "general-m"  # general still wins

    nothing = Settings(data_dir=tmp_path, llm=LLMSettings(api_key="k", model=None))
    assert not isinstance(build_fill_chooser(nothing, {}, _context()), ContextAwareAnswerChooser)
