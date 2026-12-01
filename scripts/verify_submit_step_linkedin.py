"""Live check (BUG-131): the form walk reaches the Submit step on a long form.

Logs in with the default search (``DEFAULT_SEARCH_QUERY``), then opens a long
multi-page Easy Apply job (default: the 7-page Rest form that used to exhaust
the walk's step cap right as it reached **Submit application**) and runs the
real form walk. It checks that:

1. the walk reports ``reached_terminal_step`` (so auto-submit would take over);
2. the open form really shows an enabled Submit button at that point;
3. the walk itself never clicks Submit.

Never submits: the form is closed/discarded at the end and the validation skip
journal is left untouched.
"""

import argparse
import asyncio

from src.configuration import load_settings
from src.state import DEFAULT_LOGIN_URL, DEFAULT_SEARCH_QUERY, Task2Outcome, Task5Outcome
from src.tools.answers import load_answers
from src.tools.browser import close_run, get_run, start_tasks
from src.tools.linkedin_easy_apply_fill.form_walk import core as walk_core
from src.tools.linkedin_easy_apply_fill.form_walk.submit_step import submit_step_reached
from src.tools.linkedin_easy_apply_open import open_easy_apply_form
from src.tools.linkedin_job_apply_button import read_apply_modal
from src.tools.linkedin_resume_gate import close_easy_apply_form

_DEFAULT_JOB = "https://www.linkedin.com/jobs/view/4492691027/"


async def verify(job_url: str, resume: str | None) -> None:
    settings = load_settings()
    settings.session.ask_human = False
    _result, run_id = await start_tasks(
        DEFAULT_LOGIN_URL, DEFAULT_SEARCH_QUERY, settings, progress=print, open_form=False
    )
    assert run_id, "login/search did not leave a browser session open"
    run = get_run(run_id)
    page = run.page
    try:
        await page.goto(job_url)
        await asyncio.sleep(5)
        outcome = Task2Outcome(job_title="long form job", job_selected=True)
        opened, outcome = await open_easy_apply_form(page, settings, print, outcome)
        assert opened, f"the Easy Apply form did not open: {outcome.notes!r}"

        async def keep_store(*_args, **_kwargs) -> None:
            return None

        walk_core.persist_and_close = keep_store  # keep the skip journal untouched
        task4 = await walk_core._task4_on_page(
            page,
            run.session,
            resume,
            load_answers(settings.answers_file),
            settings,
            print,
            human=Task5Outcome(),
        )
        print(
            f"walk: steps={task4.steps_advanced} filled={task4.filled_fields}/"
            f"{task4.known_fields} terminal={task4.reached_terminal_step} "
            f"notes={task4.notes!r}"
        )
        assert task4.reached_terminal_step, "the walk did not reach the Submit step"
        assert "did not reach the final step" not in task4.notes
        print("1 PASS: the walk reached the terminal step")
        assert await submit_step_reached(page), "no enabled Submit button is showing"
        print("2 PASS: an enabled Submit button is showing")
        assert not task4.submitted
        print("3 PASS: the walk did not click Submit")
    finally:
        if (await read_apply_modal(page))[0]:
            await close_easy_apply_form(page, settings, print)
        await close_run(run_id)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--job-url", default=_DEFAULT_JOB)
    parser.add_argument("--resume", default=None, help="Resume to attach (optional).")
    args = parser.parse_args()
    asyncio.run(verify(args.job_url, args.resume))
