"""Task 34: clear diverting pop-ups while walking the Easy Apply form.

A pop-up can appear between steps or right after a step advances. It is
dismissed (see :mod:`src.tools.linkedin_diverting_popup`); when that left the
form closed, Easy Apply is clicked again for the same job. A pop-up that keeps
returning stops the walk with a clear note instead of looping.
"""

from __future__ import annotations

from src.configuration import Settings
from src.tools.linkedin_diverting_popup import MAX_POPUP_DISMISSALS, dismiss_diverting_popup
from src.tools.linkedin_job_apply_button import read_apply_modal


class PopupGuard:
    """Counts pop-up dismissals for one form walk."""

    def __init__(self, page, settings: Settings, notify) -> None:
        self.page = page
        self.settings = settings
        self.notify = notify
        self.dismissed: list[str] = []

    async def clear(self) -> str | None:
        """Dismiss an open pop-up; return a stop note, or ``None`` to carry on."""
        record = await dismiss_diverting_popup(self.page, self.notify)
        if record is None:
            return None
        self.dismissed.append(f"{record['heading']!r} -> {record['button']!r}")
        if len(self.dismissed) > MAX_POPUP_DISMISSALS:
            return (
                f"a pop-up kept covering the Easy Apply form ({record['heading']!r}); "
                "stopped this job"
            )
        opened, _text = await read_apply_modal(self.page)
        if opened:
            return None
        from src.tools.linkedin_easy_apply_open import open_easy_apply_form  # lazy: cycle

        self.notify("Task 34: the form closed with the pop-up; reopening Easy Apply.")
        reopened, task2 = await open_easy_apply_form(self.page, self.settings, self.notify)
        self.dismissed.extend(task2.diverting_popups)
        if reopened:
            return None
        return f"the Easy Apply form could not be reopened after a pop-up ({task2.notes})"


__all__ = ["PopupGuard"]
