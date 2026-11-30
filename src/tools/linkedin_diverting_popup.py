"""Task 34: dismiss pop-ups that divert the agent away from the current job.

After clicking **Easy Apply** (or between form steps) LinkedIn can show a dialog
that is not the application form — for example *"This job may not be the best
fit — position yourself to stand out"* with a list of suggested jobs and the
buttons **Continue applying** / **Explore more jobs**. The agent dismisses such
a dialog and keeps applying to the **same** job.

The dialog is discovered at runtime: any visible modal/dialog that is not one
the flow already handles elsewhere (the Easy Apply form, the safety reminder,
the discard/save confirmation, the submission confirmation). The safe control
is chosen in Python (:func:`choose_popup_action`) so it is unit-testable:

1. a button that keeps the application going (**Continue applying**), else
2. the dialog's own close/dismiss control (✕ / Dismiss / Not now), else
3. Escape.

A link, or a control that navigates away (**Explore more jobs**, a suggested
job, **update your profile**), is never clicked.
"""

from __future__ import annotations

import asyncio
import re

from src.tools.browser import _loads, _safe
from src.tools.linkedin_status_overlay import emit_step

# ``action`` is "read" or the index of the control to click. The control list is
# built the same way for both calls, so an index from "read" names the same
# control on "click" (when the dialog re-rendered, the label is re-checked).
_DIVERTING_POPUP_JS = r"""
(action) => {
  const clean = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const visible = (el) => {
    if (!el) return false;
    const r = el.getBoundingClientRect();
    const st = getComputedStyle(el);
    return r.width > 0 && r.height > 0 && st.visibility !== 'hidden' && st.display !== 'none';
  };
  const handledElsewhere = (el) => {
    const text = clean(el.innerText).toLowerCase();
    if (el.classList.contains('jobs-easy-apply-modal')) return true;
    if (el.querySelector('.jobs-easy-apply-modal, .jobs-easy-apply-content')) return true;
    // The Easy Apply form: its "Apply to <company>" header. LinkedIn's SDUI
    // ``<dialog>`` names it via aria-labelledby (not an h1-h4) and, while the step
    // renders, holds only that header and a "0 notifications" heading — no inputs
    // yet — so the header must be found every way it can be labelled (T34-001).
    const labelIds = (el.getAttribute('aria-labelledby') || '').split(/\s+/).filter(Boolean);
    const labels = labelIds.map((id) => document.getElementById(id)).filter(Boolean)
      .concat(Array.from(el.querySelectorAll(
        'h1, h2, h3, h4, [role="heading"], [id*="header" i], [id*="title" i]'
      )));
    if (/^apply to\b/i.test(clean(el.innerText))) return true;
    if (labels.some((h) => /^apply to\b/i.test(clean(h.innerText)))) return true;
    if (el.querySelector(
      'input:not([type=hidden]), textarea, select, [role="radio"], [role="checkbox"]'
    )) return true;
    // Task 4 form steps, the safety reminder, the discard/save confirmation and
    // the submission confirmation are all handled by their own code.
    return new RegExp([
      'submit application', 'review your application', 'safety reminder', 'review job post',
      'discard', 'save this application', 'application (was )?sent', 'application submitted',
    ].join('|')).test(text);
  };
  const dialogs = Array.from(document.querySelectorAll(
    "[role='dialog'], [role='alertdialog'], dialog[open], .artdeco-modal"
  )).filter(visible);
  const dialog = dialogs.find((el) => !handledElsewhere(el));
  if (!dialog) return JSON.stringify({found: false});
  const heading = Array.from(dialog.querySelectorAll('h1, h2, h3, [role="heading"]'))
    .map((h) => clean(h.innerText)).find(Boolean)
    || clean(dialog.getAttribute('aria-label')) || clean(dialog.innerText).slice(0, 120);
  const controls = Array.from(dialog.querySelectorAll('button, [role="button"], a'))
    .filter(visible);
  const describe = (el, index) => ({
    index,
    label: clean(el.innerText) || clean(el.getAttribute('aria-label')),
    aria: clean(el.getAttribute('aria-label')),
    link: (el.tagName || '').toUpperCase() === 'A' || !!el.getAttribute('href'),
    dismiss: el.classList.contains('artdeco-modal__dismiss')
      || el.hasAttribute('data-test-modal-close-btn'),
  });
  if (action === 'read') {
    return JSON.stringify({found: true, heading, controls: controls.map(describe)});
  }
  const target = controls[Number(action)];
  if (!target) return JSON.stringify({found: true, clicked: false});
  target.click();
  return JSON.stringify({found: true, clicked: true});
}
""".strip()

# Buttons that keep the current application going.
_CONTINUE_RE = re.compile(
    r"^(continue( applying| application| to apply| with (my |this )?application)?|"
    r"keep applying|apply anyway|resume application|continue anyway)\b(?! (on|to) company)",
    re.IGNORECASE,
)
# The dialog's own close control (also matched on the aria-label).
_CLOSE_RE = re.compile(r"^(dismiss|close|not now|no,? thanks|maybe later|got it|cancel)\b", re.I)
# Never click these: they navigate away from the current job.
_FORBIDDEN_RE = re.compile(
    r"explore|more jobs|similar jobs|other jobs|view job|see (all|more|job)|update (your )?profile|"
    r"learn more|company website|premium|try for|review job",
    re.IGNORECASE,
)

# How often a pop-up may be dismissed for one job before giving up on it.
MAX_POPUP_DISMISSALS = 3
_SETTLE_SECONDS = 0.5


def choose_popup_action(controls: list[dict]) -> tuple[str, dict | None]:
    """Pick the safe control: ``("continue"|"close", control)`` or ``("escape", None)``."""
    safe = [
        c
        for c in controls
        if not c.get("link")
        and not _FORBIDDEN_RE.search(f"{c.get('label', '')} {c.get('aria', '')}")
    ]
    for control in safe:
        if _CONTINUE_RE.search(str(control.get("label") or "")):
            return "continue", control
    for control in safe:
        names = (str(control.get("aria") or ""), str(control.get("label") or ""))
        if control.get("dismiss") or any(_CLOSE_RE.search(name) for name in names):
            return "close", control
    return "escape", None


async def read_diverting_popup(page) -> dict | None:
    """The open diverting pop-up as ``{"heading", "controls"}``, or ``None``."""
    if page is None:
        return None
    payload = _loads(await _safe(page.evaluate(_DIVERTING_POPUP_JS, "read"), ""))
    return payload if payload.get("found") else None


async def dismiss_diverting_popup(page, notify=None) -> dict | None:
    """Dismiss a diverting pop-up if one is open.

    Returns ``None`` when no pop-up was showing, else a record
    ``{"heading", "action", "button", "closed"}`` (``closed`` is whether the
    pop-up is gone afterwards). The record is logged to ``notify`` and the
    on-page status panel.
    """
    notify = notify or (lambda _message: None)
    popup = await read_diverting_popup(page)
    if popup is None:
        return None
    heading = str(popup.get("heading") or "(untitled pop-up)")
    action, control = choose_popup_action(list(popup.get("controls") or []))
    button = "Escape"
    clicked = False
    if control is not None:
        names = (control.get("label"), control.get("aria"))
        if action == "close":  # an icon close button's text is just "X"/"✕"
            names = names[::-1]
        button = str(next((n for n in names if n), action))
        result = _loads(
            await _safe(page.evaluate(_DIVERTING_POPUP_JS, str(control.get("index"))), "")
        )
        clicked = bool(result.get("clicked"))
    if not clicked:
        button = "Escape" if control is None else f"{button} (then Escape)"
        await _safe(page.press("Escape"))
    await asyncio.sleep(_SETTLE_SECONDS)
    closed = await read_diverting_popup(page) is None
    notify(
        f"Task 34: dismissed pop-up {heading!r} via {button!r}"
        + ("" if closed else " - it is still open")
        + "."
    )
    emit_step(notify, f"Dismissed pop-up '{heading}' via '{button}' - continuing this job...")
    return {"heading": heading, "action": action, "button": button, "closed": closed}


__all__ = [
    "MAX_POPUP_DISMISSALS",
    "choose_popup_action",
    "dismiss_diverting_popup",
    "read_diverting_popup",
]
