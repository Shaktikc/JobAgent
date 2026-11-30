# Task 34 bugs

## T34-001 — The rendering Easy Apply dialog was dismissed as a diverting pop-up

- **Symptom** In the first live check the agent logged "dismissed pop-up '0 notifications' via 'Dismiss'", closing the real Easy Apply form and clicking Easy Apply again.
- **Root cause** LinkedIn's SDUI Easy Apply `<dialog>` names its "Apply to <company>" header through `aria-labelledby`, not an `h1`-`h4`. While a step is rendering it holds only that header and a "0 notifications" heading, with no inputs yet, so the pop-up detector's form exclusion did not recognise it.
- **Fix** The detector now also treats a dialog as the Easy Apply form when its labelled-by element, any heading or `*header*`/`*title*` element, or its own leading text starts with "Apply to". The live harness also fails if it dismisses anything other than the expected pop-up.
- **Status** 🟢 Fixed
- **Evidence** `src/tools/linkedin_diverting_popup.py` and `scripts/verify_task34_linkedin.py`. A live DOM probe showed the `<dialog data-testid="dialog" aria-labelledby="dialog-header">` with text "Apply to Born Creators Group 0 notifications". After the fix, all five live checks passed and only the replica pop-up was dismissed. Commit pending.

## T34-002 — An icon close button was logged as "X"

- **Symptom** The mid-walk log read "dismissed pop-up … via 'X'" instead of naming the close control.
- **Root cause** The logged label preferred the button's text over its `aria-label`. An icon button's text is only a glyph.
- **Fix** A close action now logs the `aria-label` first (for example "Dismiss").
- **Status** 🟢 Fixed
- **Evidence** `src/tools/linkedin_diverting_popup.py`. The live walk logged "via 'Dismiss'". Commit pending.
