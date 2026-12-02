"""Opt-in live-browser test for Task 35's best-answer fallback.

It serves a self-contained Easy Apply fixture copied from the KordaMentha form
that stalled on 2026-12-01:

1. **"What motivated you to apply to KordaMentha, and how do your skills and
   experience align with the role and our firm values?"** — the grounded pass and
   Task 31's second look both miss, so the best answer must fill it without the
   human banner.
2. **"What are your salary expectations for this role?"** — a factual question; it
   is never best-guessed and still goes to Task 5.

The test drives the **real** Task 4 fill path in a real Chromium window with a
fake LLM, so it proves routing, the DOM fill, provenance, and the Task 9 line.

Enable it (the ``browser`` extra must be installed)::

    $env:AUTOJOB_TASK35_LIVE="1"
    uv run pytest tests/integration/test_task35_best_answer_live.py -s
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from types import SimpleNamespace

import pytest

from src.configuration import LLMSettings, SessionSettings, Settings
from src.state import JobAnswerContext, JobDescription, Task5Outcome
from src.tools import browser as browser_tools
from src.tools.job_context_answers import ContextAwareAnswerChooser
from src.tools.llm_answers import QuestionDecision

pytest.importorskip("browser_use")

pytestmark = [
    pytest.mark.skipif(
        not os.environ.get("AUTOJOB_TASK35_LIVE"),
        reason="set AUTOJOB_TASK35_LIVE=1 to run the live Task 35 browser test",
    ),
    pytest.mark.filterwarnings("ignore::pytest.PytestUnraisableExceptionWarning"),
]

_QUESTION = (
    "What motivated you to apply to KordaMentha, and how do your skills and "
    "experience align with the role and our firm values?*"
)
_SALARY = "What are your salary expectations for this role?*"
_BEST = (
    "I applied to KordaMentha because the Manager - Data Analytics and AI role pairs "
    "forensic data analytics with AI, and I build retrieval-augmented generation "
    "systems in Python that turn messy data into decisions clients trust."
)

_FORM = """<!doctype html>
<html><head><meta charset="utf-8"><title>Easy Apply</title></head><body>
<div class="jobs-easy-apply-modal" role="dialog">
  <h3>Apply to KordaMentha</h3>
  <div class="jobs-easy-apply-form-element">
    <label for="q1">__QUESTION__</label>
    <textarea id="q1" name="q1" required></textarea>
  </div>
  <div class="jobs-easy-apply-form-element">
    <label for="q2">__SALARY__</label>
    <textarea id="q2" name="q2" required></textarea>
  </div>
  <footer class="artdeco-modal__actionbar">
    <button id="submit" aria-label="Submit application">Submit application</button>
  </footer>
</div>
<script>
  window.__submitted = false;
  document.getElementById('submit').addEventListener('click', function () {
    window.__submitted = true;
  });
</script>
</body></html>
""".replace("__QUESTION__", _QUESTION).replace("__SALARY__", _SALARY)

_READ_STATE_JS = """() => JSON.stringify({
  q1: document.getElementById('q1').value,
  q2: document.getElementById('q2').value,
  submitted: window.__submitted === true
})"""


def _context() -> JobAnswerContext:
    return JobAnswerContext(
        job_description=JobDescription(
            title="Manager - Data Analytics and AI",
            company="KordaMentha",
            location="Sydney",
            body="KordaMentha helps clients with forensic data analytics and AI.",
        ),
        resume_path="resumes/ai.txt",
        resume_text="AI engineer building retrieval-augmented generation systems in Python.",
    )


class _FakeClient:
    """Grounded passes miss; only the best-answer prompt gets an answer."""

    def __init__(self) -> None:
        self.chat = self
        self.completions = self
        self.systems: list[str] = []

    def with_options(self, **kwargs):
        return self

    async def create(self, **kwargs):
        system = kwargs["messages"][0]["content"]
        self.systems.append(system)
        if "BEST reasonable answer" in system:
            body = {"answer": _BEST, "rationale": "role fit"}
        else:
            body = {"job_specific": True, "answer": "", "rationale": "no verbatim evidence"}
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(body)))]
        )


class _RecordingStatus:
    def __init__(self) -> None:
        self.llm_lines: list[str] = []

    def llm(self, action: str, detail: str = "") -> None:
        self.llm_lines.append(f"LLM: {action}" + (f" - {detail}" if detail else ""))

    def step(self, message: str) -> None:
        pass

    def __call__(self, message: str) -> None:
        pass


async def _unknown_store(question: str, field_type: str, options: list[str]) -> QuestionDecision:
    return QuestionDecision(question=question)


async def test_motivation_question_is_filled_with_the_best_answer(
    tmp_path: Path, monkeypatch
) -> None:
    from src.tools.linkedin_easy_apply_fill import form_walk

    settings = Settings(
        session=SessionSettings(
            headless=True,
            post_click_wait_seconds=0.0,
            ask_human=True,
            ask_timeout_seconds=5.0,
            ask_poll_seconds=0.1,
            easy_apply_timeout_seconds=10.0,
        ),
        data_dir=tmp_path / "data",
        llm=LLMSettings(api_key="k", model="m"),
    )
    page_file = tmp_path / "easy_apply.html"
    page_file.write_text(_FORM, encoding="utf-8")
    store = {"about me": "I enjoy turning messy data into decisions clients trust."}
    chooser = ContextAwareAnswerChooser(_context(), settings.llm, store, _unknown_store)
    client = _FakeClient()
    chooser._context_chooser._client = client
    asked: list[str] = []

    async def fake_ask(page, question, field_type, hint, settings, notify, human, **kwargs):
        asked.append(question)
        return None

    monkeypatch.setattr(form_walk.core, "ask_human_for_answer", fake_ask)

    browser = browser_tools.build_browser(settings)
    await browser.start()
    page = await browser.new_page()
    status = _RecordingStatus()
    try:
        await page.goto(page_file.as_uri())
        await browser_tools._wait_for_load(page, 10)
        outcome = await browser_tools._task4_on_page(
            page, browser, None, store, settings, status,
            human=Task5Outcome(), chooser=chooser, context=_context(),
        )
        state = json.loads(await page.evaluate(_READ_STATE_JS))
    finally:
        await browser.kill()

    assert state["q1"] == _BEST
    assert state["q2"] == ""
    assert state["submitted"] is False
    assert asked == [_SALARY]  # the motivation question never reached the human

    record = {field.question: field for field in outcome.fields}[_QUESTION]
    assert record.best_answer is True and record.answered_by == "llm"
    assert record.answer_source == "resume+job_description+answers"
    assert sum("BEST reasonable answer" in system for system in client.systems) == 1
    assert any(
        "best answer from the job description + your resume + your stored answers" in line
        for line in status.llm_lines
    )
    assert outcome.submitted is False
