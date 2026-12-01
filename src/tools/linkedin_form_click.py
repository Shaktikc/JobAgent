"""Click an Easy Apply footer button (Next / Review / Submit) safely (BUG-132).

A browser-use click is a real mouse click at the button's centre. In a short
browser window the Easy Apply footer is cut off at the bottom of the
``<dialog>``, so the centre point lands on the dialog itself, not on the
button. LinkedIn takes that as "close the form" and opens **Save this
application?**, which then covers the button so later clicks fail too.

:func:`click_form_button` therefore:

1. closes a **Save this application?** prompt via its own **Dismiss** (✕)
   control. It never clicks *Discard* or *Save*, so the application stays open
   unchanged;
2. scrolls the button into view and hit-tests its centre;
3. mouse-clicks only when the button really is on top there, and otherwise
   (or when ``dom_click`` is set) calls the button's own DOM ``click()``.
"""

from __future__ import annotations

import asyncio
import json

# Dismiss LinkedIn's "Save this application?" prompt (only its ✕), then bring
# the button into view and report whether its centre hits the button itself.
_PREPARE_JS = r"""() => {
  let closedPrompt = false;
  Array.from(document.querySelectorAll('dialog, [role="dialog"], [role="alertdialog"]'))
    .filter((d) => d.getClientRects().length
      && /^\s*save this application\?/i.test(d.innerText || ''))
    .forEach((d) => {
      const x = Array.from(d.querySelectorAll('button')).find((b) =>
        /^dismiss$/i.test((b.getAttribute('aria-label') || '').trim()));
      if (x) { x.click(); closedPrompt = true; }
    });
  this.scrollIntoView({block: 'center', inline: 'nearest', behavior: 'instant'});
  const r = this.getBoundingClientRect();
  const x = r.left + r.width / 2, y = r.top + r.height / 2;
  const inView = r.width > 0 && r.height > 0 && x >= 0 && y >= 0
    && x < innerWidth && y < innerHeight;
  const top = inView ? document.elementFromPoint(x, y) : null;
  return JSON.stringify({
    closedPrompt: closedPrompt,
    onTop: !!top && (top === this || this.contains(top)),
  });
}"""


async def click_form_button(element, *, dom_click: bool = False) -> str:
    """Click a footer button; return ``"mouse"`` or ``"dom"`` (how it was clicked)."""
    try:
        state = json.loads(await element.evaluate(_PREPARE_JS) or "{}")
    except Exception:
        state = {}
    if state.get("closedPrompt"):
        await asyncio.sleep(0.3)  # let the prompt close before re-checking the button
        try:
            state = json.loads(await element.evaluate(_PREPARE_JS) or "{}")
        except Exception:
            state = {}
    # Only a hit-test that *answered* "not on top" switches to the DOM click; an
    # unreadable state keeps the ordinary mouse click.
    if dom_click or state.get("onTop") is False:
        await element.evaluate("() => this.click()")
        return "dom"
    await asyncio.sleep(0.05)  # settle the scroll before browser-use measures the click
    await element.click()
    return "mouse"


__all__ = ["click_form_button"]
