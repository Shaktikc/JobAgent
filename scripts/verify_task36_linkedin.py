"""Live check (Task 36): a salary-range choice is answered from the stored salary + $10k.

Logs in and runs the default search (``DEFAULT_SEARCH_QUERY``), opens the first
Easy Apply job, and adds to the live form step the two required salary controls
that stalled on 2026-12-01 (KordaMentha):

1. a ``<select>`` "What are your salary expectations (inclusive of
   superannuation) for this role:*" with the real option list; and
2. a radio group with the same ranges written in ``k`` form.

The real Task 4 fill step answers them with the real chooser and the real
stored answers, first with the configured LLMs and then with no LLM at all. The
human banner must never open, and each control must hold the range that fits the
stored salary + $10,000 (120,000 → ``$120,000 - $140,000``). Never submits: the
form is closed/discarded at the end, and answers.json / derived_answers.json are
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
from src.tools.salary_range_choice import (
    SALARY_RANGE_UPLIFT,
    choose_salary_option,
    find_stored_salary,
)

_MAX_JOBS = 5
_SELECT_ID = "autojob-task36-salary-select"
_RADIO_NAME = "autojob-task36-salary-radio"
SELECT_QUESTION = (
    "What are your salary expectations (inclusive of superannuation) for this role:*"
)
RADIO_QUESTION = "Expected annual salary package?*"
SELECT_OPTIONS = [
    "$50,000 - $60,000", "$60,000 - $70,000", "$70,000 - $80,000", "$80,000 - $100,000",
    "$100,000 - $120,000", "$120,000 - $140,000", "$140,000 - $160,000",
    "$160,000 - $175,000", "$175,000+",
]
RADIO_OPTIONS = ["Under $100k", "$100k - $125k", "$125k - $150k", "$150k+"]

# Insert the two required controls into the open form step, found with the app's
# own ``findApplyRoot()`` so the classic-modal and inline layouts both work.
_INJECT_JS = (
    "(args) => {"
    + FIND_APPLY_ROOT_JS
    + r"""
  const [selectId, selectQuestion, selectOptions, radioName, radioQuestion, radioOptions] = args;
  if (document.getElementById(selectId)) return 'ok';
  const root = findApplyRoot();
  if (!root) return 'no apply root';
  // LinkedIn enforces Trusted Types, so build nodes instead of using innerHTML.
  const selectBlock = document.createElement('div');
  selectBlock.className = 'jobs-easy-apply-form-element';
  const label = document.createElement('label');
  label.textContent = selectQuestion;
  label.htmlFor = selectId;
  const select = document.createElement('select');
  select.id = selectId;
  select.name = selectId;
  select.required = true;
  for (const [text, value] of [['Select an option', 'Select an option'],
                               ...selectOptions.map((t) => [t, t])]) {
    const option = document.createElement('option');
    option.textContent = text;
    option.value = value;
    select.appendChild(option);
  }
  selectBlock.append(label, select);

  const fieldset = document.createElement('fieldset');
  fieldset.className = 'jobs-easy-apply-form-element';
  const legend = document.createElement('legend');
  legend.textContent = radioQuestion;
  fieldset.appendChild(legend);
  radioOptions.forEach((text, i) => {
    const row = document.createElement('div');
    const input = document.createElement('input');
    input.type = 'radio';
    input.name = radioName;
    input.id = `${radioName}-${i}`;
    input.value = text;
    input.required = true;
    const optionLabel = document.createElement('label');
    optionLabel.htmlFor = input.id;
    optionLabel.textContent = text;
    row.append(input, optionLabel);
    fieldset.appendChild(row);
  });

  const controls = [...root.querySelectorAll('input, select, textarea')]
    .filter((el) => el.type !== 'hidden');
  const anchor = controls.length ? controls[0].closest('div') : null;
  for (const block of [selectBlock, fieldset]) {
    if (anchor && anchor.parentElement) anchor.parentElement.insertBefore(block, anchor);
    else (root.querySelector('form') || root).appendChild(block);
  }
  return 'ok';
}"""
)

_RESET_JS = """([selectId, radioName]) => {
  document.getElementById(selectId).selectedIndex = 0;
  document.querySelectorAll(`input[name="${radioName}"]`).forEach((r) => { r.checked = false; });
}"""

_READ_JS = """([selectId, radioName]) => {
  const select = document.getElementById(selectId);
  const checked = document.querySelector(`input[name="${radioName}"]:checked`);
  return [select.options[select.selectedIndex].text, checked ? checked.value : ''];
}"""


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
    store = load_answers(settings.answers_file)
    stored = find_stored_salary(SELECT_QUESTION, store)
    assert stored is not None, "answers.json has no stored salary figure"
    target = stored[1] + SALARY_RANGE_UPLIFT
    want_select = choose_salary_option(target, SELECT_OPTIONS)
    want_radio = choose_salary_option(target, RADIO_OPTIONS)
    print(f"stored salary {stored[1]:,.0f} ({stored[0]!r}) + {SALARY_RANGE_UPLIFT:,} = "
          f"{target:,.0f} -> select {want_select!r}, radio {want_radio!r}")

    result, run_id = await start_tasks(
        DEFAULT_LOGIN_URL, DEFAULT_SEARCH_QUERY, settings, progress=print, open_form=False
    )
    assert run_id, "login/search did not leave a browser session open"
    run = get_run(run_id)
    page = run.page
    try:
        title = (result.task2.job_title if result.task2 else "") or "selected job"
        title = await _open_form(page, run_id, settings, title)
        job = result.job_description
        print(f"job: {title!r}")
        args = [_SELECT_ID, SELECT_QUESTION, SELECT_OPTIONS,
                _RADIO_NAME, RADIO_QUESTION, RADIO_OPTIONS]
        injected = str(await page.evaluate(_INJECT_JS, args))
        assert injected == "ok", f"could not add the questions: {injected}"
        resume = next(Path(settings.resumes_dir).glob("*.pdf"))
        context = build_job_context(job, str(resume), settings.resume_descriptions_file)

        with TemporaryDirectory(dir=settings.data_dir) as temp:
            settings.answers_path = Path(temp) / "answers.json"
            settings.derived_answers_path = Path(temp) / "derived_answers.json"
            for mode in ("configured LLMs", "no LLM"):
                if mode == "no LLM":
                    settings.llm.model = None
                    settings.llm.answers_model = None
                await page.evaluate(_RESET_JS, [_SELECT_ID, _RADIO_NAME])
                fields = [
                    f for f in (await read_form(page))[2]
                    if f["question"] in {SELECT_QUESTION, RADIO_QUESTION}
                ]
                kinds = sorted({f.get("kind") for f in fields})
                assert kinds == ["radio", "select"], f"injected controls not read: {fields}"
                human = Task5Outcome()

                async def ask(q, control, mode=mode):
                    raise AssertionError(f"the human banner opened during {mode}: {q!r}")

                chooser = build_fill_chooser(settings, dict(store), context)
                attempts = AnswerAttempts(settings, human, chooser, ask, print, dict(store))
                _known, _filled, unknown, records = await _fill_step(
                    page, fields, dict(store), settings, ask=attempts.ask, human=human,
                    chooser=attempts.choose, status=run.reporter,
                )
                select_text, radio_value = await page.evaluate(_READ_JS, [_SELECT_ID, _RADIO_NAME])
                for record in records:
                    print(f"{mode}: {record.question!r} filled={record.filled} "
                          f"by={record.answered_by} type={record.question_type!r} "
                          f"key={record.matched_key!r} rationale={record.rationale!r}")
                print(f"{mode}: select shows {select_text!r}, radio checked {radio_value!r}")
                assert not unknown and human.asked == 0, "a salary question was left for the human"
                assert all(r.filled and r.question_type == "salary range" for r in records)
                assert select_text == want_select, f"select shows {select_text!r}"
                assert radio_value == want_radio, f"radio checked {radio_value!r}"
                print(f"PASS {mode}")
            assert not settings.answers_file.exists()
        print("PASS: no banner, salary ranges chosen from the stored salary + $10k, "
              "stores untouched, nothing submitted")
    finally:
        if (await read_apply_modal(page))[0]:
            await close_easy_apply_form(page, settings, print)
        await close_run(run_id)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    asyncio.run(verify())
