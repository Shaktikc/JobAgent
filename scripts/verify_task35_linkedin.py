"""Live check (Task 35): a motivation / fit question is answered without the human.

Logs in and runs the default search (``DEFAULT_SEARCH_QUERY``), opens the first
Easy Apply job, and adds one required textarea to the live form step that asks
the question that stalled on 2026-12-01, with the real company's name:

    "What motivated you to apply to <company>, and how do your skills and
    experience align with the role and our firm values?*"

The real Task 4 fill step answers it with the real LLM, the current job
description, the best-matching resume, and the stored answers, in two modes:

1. **ordinary** — the normal path (grounded answer, else the best answer);
2. **forced grounded miss** — the grounded passes return nothing, so the
   best-answer fallback must fill it.

In both modes the human banner must never open, the textarea must hold the
answer, and the answer must name the company. Never submits: the form is
closed/discarded at the end, and answers.json / derived_answers.json are
redirected to a temporary folder so the real stores are untouched.
"""

import argparse
import asyncio
from pathlib import Path
from tempfile import TemporaryDirectory

from src.configuration import load_settings
from src.state import DEFAULT_LOGIN_URL, DEFAULT_SEARCH_QUERY, Task2Outcome, Task5Outcome
from src.tools.answers import load_answers
from src.tools.browser import FIND_APPLY_ROOT_JS, close_run, get_run, start_tasks
from src.tools.job_context import build_job_context
from src.tools.job_context_answers import build_fill_chooser
from src.tools.linkedin_apply_loop import open_next_job
from src.tools.linkedin_easy_apply_fill.field_filling import _fill_step
from src.tools.linkedin_easy_apply_fill.form_queries import read_form
from src.tools.linkedin_easy_apply_open import open_easy_apply_form
from src.tools.linkedin_job_apply_button import read_apply_modal
from src.tools.linkedin_resume_gate import close_easy_apply_form, normalize_title
from src.tools.linkedin_validation.required_answers import AnswerAttempts
from src.tools.llm_answers import QuestionDecision

_MAX_JOBS = 5
_FIELD_ID = "autojob-task35-motivation"

# Insert one required textarea into the open form step, found with the app's own
# ``findApplyRoot()`` so the classic-modal and inline layouts both work.
_INJECT_JS = (
    "(id, question) => {"
    + FIND_APPLY_ROOT_JS
    + r"""
  if (document.getElementById(id)) return 'ok';
  const root = findApplyRoot();
  if (!root) return 'no apply root';
  const block = document.createElement('div');
  block.className = 'jobs-easy-apply-form-element';
  // LinkedIn enforces Trusted Types, so build nodes instead of using innerHTML.
  const label = document.createElement('label');
  label.textContent = question;
  label.htmlFor = id;
  const area = document.createElement('textarea');
  area.id = id;
  area.name = id;
  area.required = true;
  block.append(label, area);
  const controls = [...root.querySelectorAll('input, select, textarea')]
    .filter((el) => el.type !== 'hidden');
  const anchor = controls.length ? controls[0].closest('div') : null;
  if (anchor && anchor.parentElement) anchor.parentElement.insertBefore(block, anchor);
  else (root.querySelector('form') || root).appendChild(block);
  return 'ok';
}"""
)


class _ForcedGroundedMiss:
    """Grounded passes return nothing; the best answer uses the real chooser."""

    def __init__(self, real) -> None:
        self._real = real

    async def __call__(self, question, field_type, options, *, second_look=False):
        return QuestionDecision(question=question, job_specific=True, rationale="forced miss")

    async def best_answer(self, question, field_type, options):
        return await self._real.best_answer(question, field_type, options)


async def _open_form(page, run_id, settings, title):
    skipped: list[str] = []
    for _attempt in range(_MAX_JOBS):
        outcome = Task2Outcome(job_title=title, job_selected=True)
        opened, outcome = await open_easy_apply_form(page, settings, print, outcome)
        if opened and not outcome.safety_reminder_skipped:
            return title
        skipped.append(normalize_title(title))
        nxt = await open_next_job(run_id, settings, print, skip_titles=skipped)
        assert nxt.opened, f"no next job to try: {nxt.reason}"
        title = nxt.task2.job_title or "selected job"
    raise RuntimeError("no Easy Apply form opened")


async def verify() -> None:
    settings = load_settings()
    settings.session.ask_human = True  # the banner is available, but must never be used
    result, run_id = await start_tasks(
        DEFAULT_LOGIN_URL, DEFAULT_SEARCH_QUERY, settings, progress=print, open_form=False
    )
    assert run_id, "login/search did not leave a browser session open"
    run = get_run(run_id)
    page = run.page
    try:
        title = (result.task2.job_title if result.task2 else "") or "selected job"
        title = await _open_form(page, run_id, settings, title)
        from src.tools.linkedin_best_matching_resume import read_job_description

        job = result.job_description
        if normalize_title(job.title) != normalize_title(title) or not job.is_read:
            job = await read_job_description(page)
        company = job.company or "the company"
        print(f"job: {title!r} at {company!r} ({len(job.body)} description chars)")
        question = (
            f"What motivated you to apply to {company}, and how do your skills and "
            "experience align with the role and our firm values?*"
        )
        injected = str(await page.evaluate(_INJECT_JS, _FIELD_ID, question))
        assert injected == "ok", f"could not add the question: {injected}"
        resume = next(Path(settings.resumes_dir).glob("*.pdf"))
        context = build_job_context(job, str(resume), settings.resume_descriptions_file)
        store = load_answers(settings.answers_file)

        with TemporaryDirectory(dir=settings.data_dir) as temp:
            settings.answers_path = Path(temp) / "answers.json"
            settings.derived_answers_path = Path(temp) / "derived_answers.json"
            for mode in ("ordinary", "forced grounded miss"):
                await page.evaluate(
                    f"() => {{ document.getElementById('{_FIELD_ID}').value = ''; }}"
                )
                fields = [f for f in (await read_form(page))[2] if f["question"] == question]
                assert len(fields) == 1 and not fields[0].get("value"), fields
                human = Task5Outcome()

                async def ask(q, control, mode=mode):
                    raise AssertionError(f"the human banner opened during {mode}: {q!r}")

                chooser = build_fill_chooser(settings, dict(store), context)
                if mode == "forced grounded miss":
                    chooser._context_chooser = _ForcedGroundedMiss(chooser._context_chooser)
                attempts = AnswerAttempts(settings, human, chooser, ask, print, dict(store))
                _filled, _known, unknown, records = await _fill_step(
                    page, fields, dict(store), settings, ask=attempts.ask, human=human,
                    chooser=attempts.choose, status=run.reporter,
                )
                record = records[0]
                value = await page.evaluate(
                    f"() => document.getElementById('{_FIELD_ID}').value"
                )
                print(
                    f"{mode}: filled={record.filled} by={record.answered_by} "
                    f"best_answer={record.best_answer} source={record.answer_source!r}\n"
                    f"  answer: {value}"
                )
                assert not unknown and human.asked == 0, "the question was left for the human"
                assert record.filled and record.answered_by == "llm" and value == record.value
                assert company.lower().split()[0] in value.lower(), "answer does not name company"
                if mode == "forced grounded miss":
                    assert record.best_answer, "the best-answer fallback did not fill it"
                    assert attempts.audit()[0].best_answer_found
                print(f"PASS {mode}")
            assert not settings.answers_file.exists()
        print("PASS: no banner, answers named the company, stores untouched, nothing submitted")
    finally:
        if (await read_apply_modal(page))[0]:
            await close_easy_apply_form(page, settings, print)
        await close_run(run_id)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    asyncio.run(verify())
