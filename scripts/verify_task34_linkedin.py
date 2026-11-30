"""Live check (Task 34): diverting pop-ups are dismissed and the same job is applied to.

Logs in and runs the default search (``DEFAULT_SEARCH_QUERY``) with the job
selected but Easy Apply closed. LinkedIn shows the "This job may not be the best
fit" pop-up only for some jobs, so the check also installs a replica of it on
the live page (same buttons as the user's screenshot) that appears on the first
Easy Apply click and again in the middle of the form walk:

1. no pop-up is reported on the plain results page (no false positive);
2. ``open_easy_apply_form`` dismisses the pop-up via **Continue applying** and
   the real Easy Apply form opens for the same job;
3. the open Easy Apply form itself is never reported as a pop-up;
4. a pop-up covering the form mid-walk is closed and the walk fills the form;
5. **Explore more jobs**, the suggested job and **update your profile** are
   never clicked.

Never submits; the form is closed/discarded at the end and the validation skip
journal is left untouched.
"""

import argparse
import asyncio
import json

from src.configuration import load_settings
from src.state import DEFAULT_LOGIN_URL, DEFAULT_SEARCH_QUERY, Task2Outcome, Task5Outcome
from src.tools.answers import load_answers
from src.tools.browser import close_run, get_run, start_tasks
from src.tools.linkedin_apply_loop import open_next_job
from src.tools.linkedin_diverting_popup import read_diverting_popup
from src.tools.linkedin_easy_apply_fill.form_walk import core as walk_core
from src.tools.linkedin_easy_apply_open import open_easy_apply_form
from src.tools.linkedin_job_apply_button import read_apply_modal
from src.tools.linkedin_resume_gate import close_easy_apply_form, normalize_title

_MAX_JOBS = 5  # jobs to try when a real safety reminder blocks one

# Builds the replica. ``withContinue`` false gives a close-only pop-up.
_REPLICA_JS = r"""
(withContinue) => {
  window.__autojobBad = window.__autojobBad || [];
  const d = document.createElement('div');
  d.setAttribute('role', 'dialog');
  d.className = 'artdeco-modal autojob-replica';
  d.style.cssText = 'position:fixed;top:80px;left:30%;width:420px;padding:16px;'
    + 'background:#fff;border:2px solid #333;z-index:999999';
  d.innerHTML = '<button class="artdeco-modal__dismiss" aria-label="Dismiss">X</button>'
    + '<h2>This job may not be the best fit</h2><p>Position yourself to stand out</p>'
    + '<a href="/jobs/view/1/" class="bad">Senior Python Developer</a> '
    + '<a href="/in/me/" class="bad">update your profile</a> '
    + '<button class="bad">Explore more jobs</button>'
    + (withContinue ? '<button class="go">Continue applying</button>' : '');
  d.querySelectorAll('.bad').forEach((el) => el.addEventListener('click', (e) => {
    e.preventDefault(); e.stopPropagation(); window.__autojobBad.push(el.innerText);
  }));
  d.querySelector('.artdeco-modal__dismiss').addEventListener('click', () => d.remove());
  const go = d.querySelector('.go');
  if (go) go.addEventListener('click', () => {
    d.remove();
    window.__autojobPassClick = true;
    if (window.__autojobApplyEl) window.__autojobApplyEl.click();
  });
  document.body.appendChild(d);
  return true;
}
"""

# The first Easy Apply click shows the replica instead of the form.
_INTERCEPT_JS = r"""
() => {
  window.__autojobPassClick = false;
  if (window.__autojobIntercept) return true;
  window.__autojobIntercept = true;
  document.addEventListener('click', (e) => {
    const el = e.target.closest && e.target.closest(
      'button.jobs-apply-button, [aria-label^="Easy Apply to" i]');
    if (!el || window.__autojobPassClick) return;
    e.preventDefault(); e.stopImmediatePropagation();
    window.__autojobApplyEl = el;
    window.__autojobShowReplica(true);
  }, true);
  return true;
}
"""


async def verify() -> None:
    settings = load_settings()
    settings.session.ask_human = False
    _result, run_id = await start_tasks(
        DEFAULT_LOGIN_URL, DEFAULT_SEARCH_QUERY, settings, progress=print, open_form=False
    )
    assert run_id, "login/search did not leave a browser session open"
    run = get_run(run_id)
    page = run.page
    try:
        title = (_result.task2.job_title if _result.task2 else "") or "selected job"
        assert await read_diverting_popup(page) is None, "false pop-up on the results page"
        print("1 PASS: no pop-up reported on the plain results page")

        skipped: list[str] = []
        for _attempt in range(_MAX_JOBS):
            await page.evaluate(f"() => {{ window.__autojobShowReplica = {_REPLICA_JS}; }}")
            await page.evaluate(_INTERCEPT_JS)
            outcome = Task2Outcome(job_title=title, job_selected=True)
            opened, outcome = await open_easy_apply_form(page, settings, print, outcome)
            print(
                f"open {title!r}: opened={opened} popups={outcome.diverting_popups} "
                f"notes={outcome.notes!r}"
            )
            if not outcome.safety_reminder_skipped:
                break
            # The real safety reminder is skipped by design; try the next job.
            skipped.append(normalize_title(title))
            nxt = await open_next_job(run_id, settings, print, skip_titles=skipped)
            assert nxt.opened, f"no next job to try: {nxt.reason}"
            title = nxt.task2.job_title or "selected job"
        assert outcome.diverting_popups, "the replica pop-up was not dismissed"
        assert "Continue applying" in outcome.diverting_popups[0]
        others = [x for x in outcome.diverting_popups if "best fit" not in x]
        assert not others, f"dismissed a dialog that is not the pop-up: {others}"
        assert opened, "the Easy Apply form did not open after the pop-up"
        print(f"2 PASS: pop-up dismissed and the Easy Apply form opened for {title!r}")

        assert await read_diverting_popup(page) is None, "the Easy Apply form was taken as a pop-up"
        print("3 PASS: the open Easy Apply form is not reported as a pop-up")

        await page.evaluate("(c) => window.__autojobShowReplica(c)", False)

        async def keep_store(*_args, **_kwargs) -> None:
            return None

        walk_core.persist_and_close = keep_store  # keep the skip journal untouched
        task4 = await walk_core._task4_on_page(
            page,
            run.session,
            None,
            load_answers(settings.answers_file),
            settings,
            print,
            human=Task5Outcome(),
        )
        print(
            "walk: popups="
            f"{task4.diverting_popups} steps={task4.steps_advanced} filled={task4.filled_fields} "
            f"terminal={task4.reached_terminal_step} notes={task4.notes!r}"
        )
        assert task4.diverting_popups and "Dismiss" in task4.diverting_popups[0]
        others = [x for x in task4.diverting_popups if "best fit" not in x]
        assert not others, f"dismissed a form dialog mid-walk: {others}"
        assert task4.form_open and task4.fields_enumerated, "the form was not filled"
        assert not task4.submitted
        print("4 PASS: mid-walk pop-up closed and the form was walked/filled")

        bad = json.loads(await page.evaluate("() => JSON.stringify(window.__autojobBad || [])"))
        assert not bad, f"clicked a diverting control: {bad}"
        print("5 PASS: no diverting control was clicked")
    finally:
        if (await read_apply_modal(page))[0]:
            await close_easy_apply_form(page, settings, print)
        await close_run(run_id)


if __name__ == "__main__":
    argparse.ArgumentParser(description=__doc__).parse_args()
    asyncio.run(verify())
