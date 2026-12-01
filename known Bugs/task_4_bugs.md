# Task 4 — Bugs (fill the Easy Apply form)

Bugs whose root cause is in **Task 4**: enumerating the Easy Apply form, filling
known controls, attaching the resume, and advancing the steps.

See [`bug_log.md`](bug_log.md) for the master index and the entry format.
Status: 🟢 Fixed · 🟡 Fixed (superseded) · 🔴 Open · ⚪ Won't fix

| ID | Symptom (short) | Status | Fix commit(s) |
|----|-----------------|--------|---------------|
| BUG-002 | unreadable form silently looked empty → every field `NEEDS_REVIEW` | 🟢 Fixed | `24d381f` |
| BUG-003 | fill only touched the first modal step (`1/4` pages) | 🟢 Fixed | `24d381f` |
| BUG-005 | no screenshot on a failed application | 🟢 Fixed | `14719e9` |
| BUG-022 | inline hashed-class Easy Apply form not found | 🟢 Fixed | `84b0bb5` |
| BUG-023 | first matching modal was a hidden unrelated dialog | 🟢 Fixed | (Task 4 modal fix) |
| BUG-032 | walk stopped at a field-less review step ("form did not advance") | 🟢 Fixed | (uncommitted) |
| BUG-034 | "Experience on AI?" reported unknown despite the store covering it | 🟢 Fixed | (uncommitted) |
| BUG-035 | checkbox group: the human's tick was never saved (one question per option) | 🟢 Fixed | (uncommitted) |
| BUG-042 | stopped at **Review** (next step not rendered yet); optional unfilled field failed the run | 🟢 Fixed | `e5a21a2` |
| BUG-058 | optional (no `*`) questions were asked/filled, blocking the run on diversity questions | 🟡 Fixed (superseded) | `2d26b71`; Task 21 BUG-094/095 |

---

### BUG-002 — an unreadable form silently looked empty

- **Symptom:** when the agent produced no `FormField`s, `open_and_read_fields`
  returned `()`, every answer became `NEEDS_REVIEW`, and the job looked like an
  empty form.
- **Root cause:** a broken read was indistinguishable from an empty form.
- **Fix:** raise `FillError`; `_node_answer` persists `JobStatus.FAILED` before
  propagating, mirroring `_node_fill`.
- **Evidence:** `tests/unit/test_fill_read_fields.py` (8),
  `tests/unit/test_browser_agent_tasks.py`. Commit `24d381f`.

### BUG-003 — the fill only touched the first modal step

- **Symptom:** the live Easy Apply form was `1/4 pages`; only step 1 was filled.
- **Root cause:** `READ_FORM_TASK` and the fill task never advanced the modal.
- **Fix:** both advance with **Next/Continue** through every step and still never
  submit.
- **Evidence:** `tests/unit/test_fill_read_fields.py`. Commit `24d381f`.

### BUG-005 — no screenshot on a failed application

- **Symptom:** the requirement "a PNG for every application" was violated on
  failure — screenshots were captured only on success.
- **Root cause:** `fill_application` captured only the success path.
- **Fix:** capture the failing form (`tag='failure'`) before re-raising; a
  screenshot error is logged without masking the original failure.
- **Evidence:** `tests/unit/test_fill_agent.py`. Commit `14719e9`.

### BUG-022 — the inline hashed-class Easy Apply form was not found

- **Symptom:** on the AI/semantic job view the inline full-page application form
  was not recognised, so nothing was filled.
- **Root cause:** LinkedIn has two layouts — the classic artdeco modal and an
  inline form whose classes are hashed. The queries only matched the classic
  modal.
- **Fix:** `FIND_APPLY_ROOT_JS` defines `findApplyRoot()`, used by the enumerate /
  resume-options / buttons queries, to find either layout (classic dialog, or an
  inline form anchored on a phone/email control or "Apply to <company>" heading).
  `_with_apply_root` injects it into the self-contained Task 4 queries.
- **Evidence:** `src/tools/browser.py`, `src/tools/linkedin_easy_apply_fill.py`,
  `src/tools/linkedin_job_selection.py`;
  `test_task4_fills_inline_hashed_class_form`. Commit `84b0bb5`.

### BUG-023 — the first matching modal was a hidden unrelated dialog

- **Symptom:** the fill walk enumerated zero fields and filled nothing.
- **Root cause:** an unrelated hidden `.artdeco-modal` (e.g. "Save this job")
  appeared before the Easy Apply modal, and the lookup used the *first* match.
- **Fix:** prefer the Easy Apply dialog, then the first **visible** dialog holding
  form controls or "Easy Apply" text.
- **Evidence:** `src/tools/browser.py` (`FIND_APPLY_ROOT_JS`);
  `test_task4_ignores_a_hidden_dialog_before_the_easy_apply_modal`.

### BUG-032 — the walk stopped at a field-less review step ("form did not advance")

- **Symptom:** on a multi-step Easy Apply form the walk stopped at a profile
  **review/edit** step (e.g. "Work experience", shown as `3/7 pages`) with the
  note `form did not advance to a new step`, even though Next was enabled and more
  steps remained. Log tail: `fill: no resume control found on this form step;
  form did not advance to a new step; stopping before Submit`.
- **Root cause:** `_form_signature` fingerprinted a step from
  `modal.querySelector('h3')` plus the enumerated fields. On LinkedIn the first
  `<h3>` is the modal title (`Apply to <company>`, constant), and review/edit steps
  hold **no fillable controls**, so two consecutive review steps produced an
  identical fingerprint. The walk wrongly concluded Next had not advanced and
  stopped before the terminal step.
- **Fix:** `_ENUMERATE_FORM_QUERY` now also returns a `step` identity and
  `_form_signature` includes it, so field-less steps are told apart. The identity
  is the modal's progress indicator ("3/7 pages"), its headings, **and a hash of
  the modal's whole visible text**. The first attempt (progress + headings only,
  commit `97c157d`) was insufficient on the live page: the progress/step-heading
  signal did not change between the review steps, so the walk still stopped. The
  whole-text hash always changes with the step's rendered content. (Also split
  `form_queries.py` into the `form_queries/` package — `scripts.py` + `readers.py`
  — per the file-size rule.)
- **Status:** 🟢 Fixed
- **Evidence:** `src/tools/linkedin_easy_apply_fill/form_queries/scripts.py`
  (`_ENUMERATE_FORM_QUERY` step identity: progress + headings + visible-text hash),
  `src/tools/linkedin_easy_apply_fill/form_queries/readers.py` (`read_form`),
  `src/tools/linkedin_easy_apply_fill/form_walk.py` (`_form_signature`,
  `_task4_on_page`, which logs `Task 4: step N: ... step_id=...`);
  `tests/unit/test_task4_review_steps.py` (2 tests; both fail without the fix);
  live-browser reproduction with the progress indicator placed *outside* the modal
  and the step titles as plain `<div>`s (so only the text hash distinguishes the
  steps): `step_id` `text:1029807389` → `text:3706210911` → `text:2325457445`,
  `steps_advanced` 2, `reached_terminal_step` True. Commit `97c157d` (first,
  insufficient attempt) + (uncommitted enhancement).

### BUG-034 — "Experience on AI?" reported unknown even though the store covered it

- **Symptom:** the Easy Apply form asked **"Experience on AI? [Yes/No]"** while
  `data/answers.json` already held
  `"how many years of work experience do you have with artificial intelligence (ai)": "5"`.
  No stored value was literally `"Yes"`, so Task 4.1's select-only chooser picked
  none and the run reported *"AutoJobApply does not know this answer"* and handed
  the question to Task 5 — even though the answer ("Yes") is plainly entailed by
  the stored entry. Every similar rewording/entailment case was affected.
- **Root cause:** `src/tools/llm_answers.py` (Task 4.1) could only **copy** a stored
  answer string. Its `parse_decision` resolves `matched_key` against the store and
  rejected everything else, so a question whose answer was *derivable* from the
  store had no way to be answered.
- **Fix:** Task 10 adds a match-or-derive chooser
  (`src/tools/llm_answer_reasoning.py`) that returns the answer plus the stored
  `source_keys` it used, and a pure validator (`validate_decision`) that rejects
  any answer whose cited sources do not exist, any derive the cited values do not
  entail (positive years ⇒ "Yes"; zero ⇒ "No"; a non-numeric "No" cannot entail
  "No" for a different question), and any choice answer that maps to none of the
  question's options. A rejected decision stays *unknown* and flows to Task 5.
  `QuestionDecision` gained `source_keys`/`derived`/`source_summary` and
  `FormField` gained `derived`/`source_keys` for the audit trail; accepted derives
  are cached in `data/derived_answers.json` (never in `answers.json`), and Task 9's
  `LLM:` line names the source and says matched vs derived.
- **Status:** 🟢 Fixed
- **Evidence:** `src/tools/llm_answer_reasoning.py` (chooser + `validate_decision`),
  `src/tools/derived_answers.py` (the derived-answer cache),
  `src/tools/llm_answers.py` (`QuestionDecision` provenance),
  `src/tools/linkedin_easy_apply_fill/form_walk.py` (builds the reasoning chooser),
  `src/tools/linkedin_easy_apply_fill/field_filling.py` (`_decide` status + record),
  `src/state.py` (`FormField.derived`/`source_keys`), `src/nodes/fill.py` (run log);
  `tests/unit/test_llm_answer_reasoning.py` (27 tests) and
  `tests/unit/test_llm_answers.py`. Live browser run (real Chromium + real
  `deepseek/deepseek-v4.1-flash`): the fixture's "Experience on AI? [Yes/No]" filled
  **Yes** with `sources=['how many years of work experience do you have with
  artificial intelligence (ai)']`, the unknown salary question stayed for Task 5,
  `answers.json` was unchanged, the derived cache was written, and a second pass
  answered from the cache with no LLM call (uncommitted).

### BUG-035 — a checkbox group was one question per option, so the human's tick was never saved

- **Symptom:** on a "select all that apply" screening question (e.g. "Before you
  applied, where did you first encounter Propeller?*" with options LinkedIn Job Ad,
  LinkedIn Social Post, Glassdoor, ...) the Task 5 banner asked about an **option**
  ("LinkedIn Social Post") instead of the question, and ticking a checkbox did not
  save the answer. Live reproduction: the human ticked *Glassdoor* while the banner
  asked another option; nothing was captured for the question, and the run wrote
  **five bogus entries** instead — one per option text, each holding the ticked
  value (`'linkedin job ad': 'Glassdoor'`, `'glassdoor': 'Glassdoor'`, ...), so the
  real question was never learned and the agent asked it again next time.
- **Root cause:** a checkbox question is a **group** (all options share one
  question and one answer), but the fill enumerated every option as its own
  question (`_ENUMERATE_FORM_QUERY` could not read the group's question because
  LinkedIn's container classes are hashed and the option's own text won), and
  `_fill_step` handled each option independently. Task 5's answer watcher was
  therefore scoped to a **single** option's marker, so ticking any other option
  was out of scope and never captured. `_fill_field` also only ever ticked a box
  for a yes/no answer, so a stored multi-select answer could not tick anything.
- **Fix:** a checkbox question is answered as one group. A new module
  `src/tools/linkedin_easy_apply_fill/checkbox_groups.py` resolves the group's
  question in the page (`GROUP_QUESTION_JS`, injected into the enumeration query,
  replacing the option-text reading), reads **every** ticked option after a short
  settle (`READ_GROUP_TICKS_JS`), and applies an answer by ticking the matching
  boxes. `_fill_step` groups the options by their shared name/question, asks the
  LLM and then the human **once** with **all** the group's markers in scope (so a
  tick on any option is captured) and records one `FormField` for the group.
  Options already ticked are never re-clicked (`check()` on a
  `[role="checkbox"]` wrapper would untick them), the joined selection is stored
  under the group question, and an answer that maps to no option is left unknown
  for Task 5 rather than guessed.
- **Status:** 🟢 Fixed
- **Evidence:** `src/tools/linkedin_easy_apply_fill/checkbox_groups.py`,
  `.../form_queries/scripts.py` (`groupLabel` + `_with_apply_root` injection),
  `.../field_filling.py` (checkbox branch, `_fill_field` label tick);
  `tests/unit/test_task4_checkbox_groups.py` (13 tests; the key one,
  `test_fill_step_asks_once_for_the_whole_checkbox_group`, asked the option text
  four times before the fix). Live browser runs (real Chromium): variant A (no
  aria attributes), variant B (option `aria-label` = question), and variant C
  (per-option `name`s, so the shared *question* is the group key) all saved the
  group question once — `'before you applied, where did you first encounter
  propeller': 'Glassdoor, YouTube'` — kept the ticks on the page, and a stored
  multi-select answer ticked both matching boxes with no human prompt
  (uncommitted).

### BUG-042 — the walk stopped at Review before the review step rendered

- **Symptom:** on the last form step, clicking **Review** ended the run with
  `fill: form did not advance to a new step` even though Review was there; the
  run also reported `fill: some known fields were not filled` without naming the
  field.
- **Root cause:** after clicking Next/Review the walk read the form **once,
  immediately**, and treated the unchanged step as a failed advance. LinkedIn can
  render the review step a moment later, so the first read still saw the old step.
  Separately, any known-but-unfilled field (even an optional one) failed the run,
  while a required field that could not be filled was never named.
- **Fix:** after a navigation click the walk now polls for the step signature to
  change (up to the existing easy-apply timeout) and logs the new step when it
  appears. Only **required** unknown/unfilled fields block the walk or fail the
  node, and they are named with their error. Optional unfilled fields are logged
  as `known but not filled` and do not fail the run.
- **Status:** 🟢 Fixed
- **Evidence:** `src/tools/linkedin_easy_apply_fill/form_walk.py`
  (`_blocking_questions`, the advance wait), `src/nodes/fill.py` (required-only
  errors + unfilled log); `tests/unit/test_task4_review_steps.py`
  (`test_task4_waits_for_a_slow_review_step_to_render`),
  `tests/unit/test_graph.py`
  (`test_fill_node_does_not_fail_on_an_optional_unfilled_field`,
  `test_fill_node_names_the_required_fields_that_block_review`),
  `tests/integration/test_fill_form_live.py`
  (`test_task4_waits_for_an_async_review_step`). Live browser fill suite: 11/11.
  Commit `e5a21a2`.

### BUG-058 — optional (`*`-less) questions were asked/filled and paused the run

- **Symptom:** on NCS's Easy Apply diversity step the agent paused on the optional
  questions **"I identify my ethnicity as:"**, **"I Identify my gender as:"**, and
  **"I am a Veteran and have served previously?"** and showed the Task 5 banner,
  even though none carries LinkedIn's required `*` marker and the page says the
  information is voluntary. The run could not move on until the human skipped or
  answered each one.
- **Root cause:** `_fill_step` treated every unanswered control as an unknown
  question: it asked the LLM for an answer and then Task 5 for the human, without
  checking whether the control was required. Optional questions therefore paused
  the run (or were filled from the store) even though they cannot block Submit.
- **Fix:** new `required_only` module filters the enumerated fields before filling.
  A question is kept only when its label ends with `*` (or the control carries an
  explicit `required`/`aria-required` signal), and requiredness is resolved per
  choice group so every option of a required radio/checkbox question stays. An
  optional question is dropped whole — never asked, never filled, never reported
  as unknown.
- **Status:** 🟡 Fixed (superseded) — Task 21 BUG-094/095 replaces metadata-based
  requiredness and broad group propagation with each question's own visible `*`.
- **Evidence:** `src/tools/linkedin_easy_apply_fill/required_only.py`
  (`has_required_marker`, `is_required_field`, `only_required_fields`),
  `src/tools/linkedin_easy_apply_fill/field_filling.py` (`_fill_step` filters
  first), `src/tools/linkedin_easy_apply_fill/__init__.py` (re-exports);
  `tests/unit/test_required_only_questions.py` (8 tests, including a stored-answer
  optional question that stays untouched), updated required fixtures in
  `tests/unit/test_browser_tools.py`, `tests/unit/test_llm_answer_reasoning.py`,
  and `tests/integration/test_fill_form_live.py`. Live browser: the 14-test Task 4
  fill suite passed, plus a real Chromium check of a `*` text question + a `*`
  radio group next to optional ethnicity/gender/veteran controls: the two required
  answers were filled (`known=filled=2`) and all three optional controls stayed
  empty/unchecked even though the store held answers for them. Commit `2d26b71`.

### BUG-059 — an SDUI checkbox group was one question per option and the human's ticks were not saved

- **Symptom:** on Propeller Aero's **"Before you applied, where did you first
  encounter Propeller Aero?*"** (14 checkboxes), the Task 5 banner asked about the
  first *option* — "LinkedIn Job Ad", with the hint "One of: LinkedIn Job Ad" — and
  ticking the boxes never registered: the banner kept saying it did not know the
  answer and `data/answers.json` was not updated (live run 2026-10-27 09:18).
- **Root cause:** two independent defects in LinkedIn's current SDUI markup
  (captured from the live page):
  1. The group is a bare `<fieldset>` with **no legend and no aria-label**; the
     question is a `<p>` rendered just above it. `GROUP_QUESTION_JS` only looked
     for a legend/aria-label or for text before the *option list*, so it fell back
     to the option's own text. Every option became its own one-option question, so
     the banner asked an option, the hint listed one option, and a stored answer
     could never answer the real question.
  2. Ticking a box makes React replace the `div[role="checkbox"]` wrapper (dropping
     `data-autojob-fill`), and these options carry **no `name`**. The reader's
     marker lookup and its name fallback both found nothing. The watcher also
     resolved a click on the inner input/empty `label[for]` to the native input,
     whose option text is unreadable (the text lives in a sibling `<p>` and the
     input's value is `"on"`), so no click value was recorded either.
- **Fix:**
  - `GROUP_QUESTION_JS` now reads the question from the field's own wrapper
    (`legend`/`<p>` outside the group) or from the fieldset's preceding text
    sibling, so all options share one question and are answered once.
  - Both answer scripts (`_WATCH_FORM_ANSWER_JS`, `_READ_FORM_ANSWER_JS`) resolve a
    click on an inner input/`label` to its `[role="radio"]/[role="checkbox"]`
    wrapper, which owns `aria-checked` and the visible option text.
  - `_READ_FORM_ANSWER_JS` accepts the question and its option labels and, when the
    marker/name are gone, locates the live group by that question text and joins
    every checked option. `ask_human_for_answer` receives the labels from the fill
    and a multi-select answer now waits for the selection to settle (1.5 s) before
    closing the banner, so later ticks are not missed.
  - A human-answered group whose markers went stale is treated as filled instead of
    being re-clicked (clicking would toggle the human's ticks off).
- **Status:** 🟢 Fixed
- **Evidence:** `src/tools/linkedin_easy_apply_fill/checkbox_groups.py`
  (`GROUP_QUESTION_JS`, `fill_checkbox_group`),
  `src/tools/linkedin_ask_human/answer_js.py` (`resolveControl`, the
  question/option fallback), `src/tools/linkedin_ask_human/flow.py`
  (`options`, `_MULTI_SELECT_SETTLE_SECONDS`),
  `src/tools/linkedin_easy_apply_fill/form_walk.py` (forwards the group's option
  labels); `tests/unit/test_task5_form_answers.py`
  (`test_task5_reader_receives_the_question_and_its_options`) and
  `tests/integration/test_checkbox_group_live.py` (live SDUI-group regression:
  the human-ticks case and the stored-answer auto-tick case), plus the full unit
  suite. Live browser checks in real Chromium with the captured markup: the real
  Propeller job enumerated all 14 options under the one group question; an unknown
  group was asked **once** with all 14 options, three ticks were saved as
  `LinkedIn Job Ad, LinkedIn Social Post, Google Search` (record `filled=True`); a
  stored answer ticked `LinkedIn Job Ad` + `Google Search` with no banner. Node
  parsed every injected script (`node --check`). Commit `2d26b71`.

### BUG-127 — Metro Finance contact step stalls after entering the city

- **Symptom:** Six fields were counted as filled, but Next stayed on the contact step.
- **Root cause:** The autocomplete helper returned while suggestions were still loading. LinkedIn placed the click handler on a button inside the option, so clicking the wrapper missed it.
- **Fix:** Wait for a matching visible option, click its nested button when present, and report a fill failure when the suggestion times out.
- **Status:** 🟢 Fixed
- **Evidence:** src/tools/forms.py and src/tools/linkedin_easy_apply_fill/field_filling.py. The delayed nested-button fixture in tests/integration/test_fill_form_live/test_rendering.py passed. On November 18 the updated filler selected Sydney on LinkedIn job 4491786845 and Next advanced to page 2 of 3. Uncommitted on base 7ae0ebe.

### BUG-131 — Long form ran out of walk steps on the Submit page, failing the run

- **Symptom:** The 7-page Rest Easy Apply form (job 4492691027) reached its
  **Submit application** review page, but the run failed with `fill: form did not
  reach the final step within 10 steps` / `! fill: form did not advance to a new
  step` and never submitted or moved on to the next job.
- **Root cause:** Two problems together. (1) LinkedIn's global-nav
  `0 notifications` heading flickered in and out of the inline apply root, and
  the step identity included it, so re-reading the same page (`1/7 pages · Apply
  to Rest` vs `… | 0 notifications`) looked like a new step. Each page used about
  two walk iterations. (2) The 10-iteration safety cap ran out on the same
  iteration whose **Review** click opened the Submit page, and the cap branch
  never checked for Submit. So the terminal step was never reported and
  auto-submit (Task 22) never took over.
- **Fix:** New `form_walk/submit_step.py` (`enabled_submit_button`,
  `submit_step_reached`). The walk always prefers an enabled Submit button: a
  step that shows one is the terminal step. When the safety cap (raised to 20)
  is reached, the walk polls for Submit before giving up. `STEP_IDENTITY_JS`
  leaves notification-count headings out of the step identity. The walk still
  never clicks Submit itself; auto-submit does.
- **Status:** 🔴 Open — fix implemented and unit-tested. Live check of reaching Submit is still pending: Rest is now marked Applied, and OFX stops earlier on BUG-133.
- **Evidence:** `src/tools/linkedin_easy_apply_fill/form_walk/submit_step.py`,
  `src/tools/linkedin_easy_apply_fill/form_walk/core.py`, `src/tools/forms.py`
  (`STEP_IDENTITY_JS`); `tests/unit/test_form_walk_submit_step.py` (it fails
  without the fix and passes with it; the full unit suite passes);
  live check script `scripts/verify_submit_step_linkedin.py`; crash log
  `data/crash_logs/20261130-085304-782268-3fc9b4b4/run.log`. Uncommitted on
  base `e42bf70`.

### BUG-132 — Next click opened "Save this application?" and the OFX form stopped advancing

- **Symptom:** On the 9-page OFX Easy Apply form (job 4493497153) the walk
  selected the listed resume on page 2/9 and clicked **Next**. The step stayed on
  2/9, a retry also failed, and the run ended with `fill: form did not advance
  to a new step; stopping before Submit`.
- **Root cause (confirmed live):** The browser window is 707 px tall. The Next
  button's rect was `[948, 664, 54, 48]`, so its bottom (712 px) is cut off
  below the visible `<dialog>`, and `elementFromPoint` at its centre returned
  the **dialog itself**, not the button. browser-use clicks at those
  coordinates, so the click landed on the dialog edge. LinkedIn treats that as
  "close the form" and opens **Save this application?** (Dismiss / Discard /
  Save). That prompt then covered Next, so every later mouse click failed too.
  The resume click was not the cause: a live probe showed it hits its radio
  label with no prompt.
- **Fix:** New `src/tools/linkedin_form_click.py` (`click_form_button`). It
  first closes a **Save this application?** prompt via its own **Dismiss** (✕)
  only, never Discard or Save. It then scrolls the button into view and
  hit-tests its centre. It mouse-clicks only when the button really is on top,
  and otherwise calls the button's DOM `click()`. Used for the walk's
  Next/Review click (`form_walk/core.py`), the Next retry
  (`linkedin_validation/navigation.py`) and Task 22's Submit click
  (`linkedin_auto_submit.py`, which had the same clipping risk). A step that is
  still stuck now gets a mouse retry, then a DOM retry. Each retry logs a
  diagnosis (`linkedin_validation/next_click.py`: covered-by element,
  disabled, off-screen, step errors).
- **Status:** 🟢 Fixed
- **Evidence:** crash log
  `data/crash_logs/20261130-090812-984951-d30f10c4/run.log`. The live
  diagnosis logged `the Next button is covered by dialog … "Save this
  application? …"`, and the probe showed `topAtCenter: DIALOG` for the Next
  rect. After the fix, the live OFX walk advanced pages 1→2→3→4→5→6 of 9, each
  on the **first** click, with no retries and no Save prompt
  (`data/debug/verify-ofx3.log`, `verify-ofx4.log`). Tests:
  `tests/unit/test_next_click_retry.py` (clipped button → DOM click, visible
  button → mouse click, Save prompt dismissed first, stuck step → mouse then
  DOM retry plus diagnosis); the full unit suite passes. The Chromium fixture
  test `test_classic.py::test_task4_fills_form_and_prefers_listed_resume`
  also fails on committed `e42bf70`, so it predates this change. Uncommitted.

### BUG-133 — OFX salary answer "120,000" rejected as "Invalid input"; correction cannot fix it

- **Symptom:** On OFX page 6/9, "What are your salary expectations? (Excluding
  bonuses and superannuation)*" is a 20-character text box. LinkedIn rejects
  the stored answer `120,000` with only "Invalid input". The Task 20/25
  correction re-enters it (`number_to_text` conversion `not_possible`), the
  step stays blocked, and the job is skipped to the invalid-input journal.
- **Root cause:** The stored answer is a formatted number with a thousands
  separator. The field is `type=text` with no numeric metadata, and the
  question has no unit ("years", "how many …"). So `numeric_field()` was False,
  the Task 25 conversion took the `number_to_text` path, found no unit, and gave
  up. `corrected_value()` then returned `120,000` unchanged, so the same rejected
  value was re-entered. (That the field wants digits only is still inferred,
  because LinkedIn says only "Invalid input".)
- **Fix:** New `src/tools/linkedin_validation/digit_grouping.py`
  (`ungrouped_number`). After a visible rejection, `conversion_value()` first
  tries the plain-digit form of a single formatted number: it drops
  unambiguous thousands commas and a leading currency symbol/code
  (`120,000` / `$120,000` / `AUD 120,000` → `120000`). The live field
  constraints still apply. Ranges, `120k`, words and trailing units are left to
  the other repairs. `plan_conversion()` records this as `text_to_number`.
- **Status:** 🔴 Open — fix implemented and unit-tested; the live OFX re-check is
  pending (the first attempt could not start because another browser held the
  JobAgent profile).
- **Evidence:** before: live check `data/debug/verify-ofx5.log` (`msg: 'Invalid
  input 7/20'`, `direction='number_to_text', outcome='not_possible'`);
  `data/answers.json` key `what base salary would you accept for this role`.
  Fix: `src/tools/linkedin_validation/digit_grouping.py`,
  `type_conversion.py`, `conversion_flow.py`. Test:
  `tests/unit/test_digit_grouping_conversion.py` (fails without the fix, passes
  with it); the full unit suite and ruff pass. Uncommitted.
