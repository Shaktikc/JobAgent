"""Recognise the Easy Apply step that holds the Submit button (BUG-131).

The form walk hands off to auto-submit (Task 22) once it reaches the terminal
step. A step that shows an enabled **Submit application** button *is* that
terminal step, whatever else it shows and however many steps it took to get
there, so the walk always looks for Submit first instead of failing on its
step-count safety cap.
"""

from __future__ import annotations

import asyncio
import time

from src.tools.browser import _safe
from src.tools.forms import looks_like_submit
from src.tools.linkedin_easy_apply_fill.form_queries import read_form_buttons


def enabled_submit_button(buttons: list[dict]) -> dict | None:
    """Return the first enabled Submit button among ``buttons``, if any."""
    for button in buttons:
        if looks_like_submit(str(button.get("text") or "")) and not button.get("disabled"):
            return button
    return None


async def submit_step_reached(page, timeout: float = 0.0) -> bool:
    """True when the open Easy Apply form shows an enabled Submit button.

    With ``timeout`` the buttons are re-read until Submit appears or the time
    runs out, since a just-clicked Review step can render its footer late.
    """
    deadline = time.monotonic() + max(timeout, 0.0)
    while True:
        buttons = await _safe(read_form_buttons(page), [])
        if enabled_submit_button(buttons or []) is not None:
            return True
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            return False
        await asyncio.sleep(min(0.5, remaining))
