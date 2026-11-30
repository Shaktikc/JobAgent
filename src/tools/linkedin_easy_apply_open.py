"""Task 2b: open Easy Apply only after the resume matcher selects the job.

Task 2's match-first selection leaves the details pane open with the job and its
Easy Apply button visible but the form closed. This module clicks that button
once a resume has been chosen and waits for the form to appear.

Keeping the click separate from selection is what Task 16 needs: a job with no
strong resume match is skipped **without ever clicking Easy Apply**, so there is
no draft to discard and no modal to close.
"""

from __future__ import annotations

import asyncio
import time

from src.configuration import Settings
from src.state import Task2Outcome
from src.tools.browser import _pace, _safe
from src.tools.linkedin import looks_like_easy_apply_action
from src.tools.linkedin_diverting_popup import (
    MAX_POPUP_DISMISSALS,
    dismiss_diverting_popup,
    read_diverting_popup,
)
from src.tools.linkedin_job_apply_button import (
    read_apply_modal,
    wait_for_job_apply_button,
)
from src.tools.linkedin_safety_reminder import (
    close_safety_reminder,
    safety_reminder_open,
)
from src.tools.linkedin_status_overlay import emit_step


async def open_easy_apply_form(
    page,
    settings: Settings,
    notify=None,
    outcome: Task2Outcome | None = None,
) -> tuple[bool, Task2Outcome]:
    """Click the selected job's Easy Apply button; return ``(opened, task2)``.

    Idempotent: when a form is already open (for example after a self-healed
    reopen), it is reported as open without clicking again. Only a control whose
    label reads like an Easy Apply action is clicked; an external "Apply on
    company website" button is never used. The agent never clicks **Submit
    application** here.
    """
    notify = notify or (lambda _message: None)
    outcome = outcome or Task2Outcome()
    outcome.safety_reminder_skipped = False
    outcome.diverting_popup_skipped = False
    if page is None:
        outcome.notes = "no browser page to open Easy Apply on"
        return False, outcome

    dismissals = 0
    # Task 34: a diverting pop-up already on screen would otherwise pass as the form.
    record = await dismiss_diverting_popup(page, notify)
    if record is not None:
        dismissals = 1
        outcome.diverting_popups.append(f"{record['heading']!r} -> {record['button']!r}")

    opened, modal_text = await read_apply_modal(page)
    if opened:
        outcome.easy_apply_button_found = True
        outcome.application_form_opened = True
        outcome.modal_text = modal_text
        return True, outcome

    reminder = False
    while True:
        button, label = await wait_for_job_apply_button(page, settings)
        if button is None or not looks_like_easy_apply_action(label):
            if dismissals:
                # A dismissed pop-up can leave the form open without the button.
                opened, modal_text = await read_apply_modal(page)
                if opened:
                    break
            outcome.notes = "no Easy Apply button on the selected job"
            return False, outcome

        outcome.easy_apply_button_found = True
        await _safe(button.evaluate("() => this.scrollIntoView({block: 'center'})"))
        await _pace(settings)
        try:
            await button.click()
        except Exception as exc:  # noqa: BLE001 - report why the form could not open
            outcome.notes = f"Easy Apply click failed: {exc}"
            return False, outcome

        outcome.easy_apply_clicked = True
        await _pace(settings)
        opened, modal_text, seen = await _wait_for_form_or_dialog(page, settings)
        reminder = seen == "reminder"
        while seen == "popup" and dismissals < MAX_POPUP_DISMISSALS:
            # Task 34: dismiss the diverting pop-up and keep applying to this job.
            dismissals += 1
            record = await dismiss_diverting_popup(page, notify)
            if record is not None:
                outcome.diverting_popups.append(f"{record['heading']!r} -> {record['button']!r}")
            opened, modal_text, seen = await _wait_for_form_or_dialog(
                page, settings, timeout=_AFTER_POPUP_SECONDS
            )
            reminder = seen == "reminder"
        if seen == "popup" or (not opened and not reminder and dismissals >= MAX_POPUP_DISMISSALS):
            outcome.diverting_popup_skipped = True
            outcome.notes = (
                f"a pop-up kept blocking the Easy Apply form after {dismissals} dismissals; "
                "skipped the job"
            )
            notify(f"Task 34: {outcome.notes}.")
            emit_step(
                notify,
                f"A pop-up kept blocking {outcome.job_title or 'this job'} - "
                "skipping it; opening the next job.",
            )
            return False, outcome
        if opened or reminder or not dismissals:
            break
        # The pop-up was closed but the form is not open: click Easy Apply again.
        notify("Task 34: pop-up closed; clicking Easy Apply again for the same job.")

    if reminder:
        closed = await close_safety_reminder(page)
        outcome.safety_reminder_skipped = True
        outcome.notes = "Job search safety reminder appeared after Easy Apply; " + (
            "closed it and skipped the job" if closed else "could not close it; skipped the job"
        )
        notify(f"Easy Apply: {outcome.notes}.")
        emit_step(
            notify,
            f"Safety reminder shown for {outcome.job_title or 'this job'} - "
            "closed it; opening the next job.",
        )
        return False, outcome
    outcome.application_form_opened = opened
    outcome.modal_text = modal_text
    if not opened:
        outcome.notes = "Easy Apply form did not open after the click"
        return False, outcome

    notify("Task 2b: Easy Apply form opened after the resume match.")
    emit_step(
        notify,
        f"Resume matched - opening Easy Apply for {outcome.job_title or 'this job'}...",
    )
    return True, outcome


_POLL_SECONDS = 0.5
# After a pop-up is dismissed, how long to wait for the form before clicking
# Easy Apply again (a "Continue applying" click opens the form right away).
_AFTER_POPUP_SECONDS = 3.0


async def _wait_for_form_or_dialog(
    page, settings: Settings, timeout: float | None = None
) -> tuple[bool, str, str]:
    """Wait for the form or a dialog; return ``(opened, text, seen)``.

    ``seen`` is ``"form"``, ``"reminder"`` (the safety reminder), ``"popup"`` (a
    Task 34 diverting pop-up) or ``""`` on timeout. The pop-up check runs before
    the form check: a generic visible dialog can otherwise pass as the form.
    """
    if timeout is None:
        timeout = settings.session.easy_apply_timeout_seconds
    deadline = time.monotonic() + timeout
    while True:
        if await safety_reminder_open(page):
            return False, "", "reminder"
        if await read_diverting_popup(page) is not None:
            return False, "", "popup"
        opened, text = await read_apply_modal(page)
        if opened:
            return True, text, "form"
        if time.monotonic() >= deadline:
            return False, text, ""
        await asyncio.sleep(_POLL_SECONDS)


__all__ = ["open_easy_apply_form"]
