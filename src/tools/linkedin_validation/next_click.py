"""Say why a Next click did not advance the Easy Apply step (BUG-132).

The click itself is :func:`src.tools.linkedin_form_click.click_form_button`.
When a step still does not move, this reports what is on top of the button,
whether it is disabled or off-screen, and any error text on the step, so the
run log names the real reason instead of only "did not advance".
"""

from __future__ import annotations

import json

# Ask the page what is on top of the button's centre and which errors show.
_DIAGNOSE_JS = r"""() => {
  const norm = (s) => (s || '').replace(/\s+/g, ' ').trim();
  const r = this.getBoundingClientRect();
  const x = r.left + r.width / 2, y = r.top + r.height / 2;
  const top = document.elementFromPoint(x, y);
  const covered = !!top && top !== this && !this.contains(top);
  const describe = (el) => el ? (el.tagName.toLowerCase()
    + (el.id ? '#' + el.id : '')
    + (el.className && typeof el.className === 'string'
      ? '.' + el.className.trim().split(/\s+/).slice(0, 3).join('.') : '')
    + ' "' + norm(el.innerText).slice(0, 60) + '"') : '';
  const root = this.closest('dialog, [role="dialog"], form, .artdeco-modal') || document.body;
  const errors = Array.from(root.querySelectorAll(
    '[role="alert"], .artdeco-inline-feedback--error, [data-test-form-element-error-messages], '
    + '[id*="error"], .artdeco-toast-item'))
    .filter((el) => el.getClientRects().length)
    .map((el) => norm(el.innerText)).filter(Boolean).slice(0, 5);
  return JSON.stringify({
    disabled: !!this.disabled || this.getAttribute('aria-disabled') === 'true',
    inViewport: r.bottom > 0 && r.top < innerHeight && r.width > 0 && r.height > 0,
    covered: covered,
    coveredBy: covered ? describe(top) : '',
    errors: errors,
  });
}"""


async def diagnose_next(element) -> str:
    """One line describing why Next may not advance (empty when nothing is seen)."""
    try:
        info = json.loads(await element.evaluate(_DIAGNOSE_JS) or "{}")
    except Exception as exc:  # diagnostics must never break the walk
        return f"Next diagnostics failed ({type(exc).__name__})"
    parts = []
    if info.get("disabled"):
        parts.append("the Next button is disabled")
    if not info.get("inViewport"):
        parts.append("the Next button is off-screen")
    if info.get("covered"):
        parts.append(f"the Next button is covered by {info.get('coveredBy') or 'another element'}")
    if info.get("errors"):
        parts.append("step errors: " + " | ".join(info["errors"]))
    return "; ".join(parts)
