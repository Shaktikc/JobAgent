# Task 36 — Pick the salary range option from the stored salary answer plus $10k

**Status:** 🟡 In progress

**Goal:** When an Easy Apply question asks for the applicant's **salary
expectation** and the answer is a **choice control whose options are salary
ranges** (for example a `<select>` with `$50,000 - $60,000`, …,
`$120,000 - $140,000`, …, `$175,000+`), answer it automatically from the
stored ("ground") salary answer in `data/answers.json`:

1. Read the stored salary figure (today:
   `"what base salary would you accept for this role": "120,000"`).
2. Add **$10,000** to it (120,000 → **130,000**).
3. Select the range option that contains that target
   (130,000 → **`$120,000 - $140,000`**).

In short: a salary-range dropdown never reaches the Task 5 "JobAgent does not
know this answer" banner while a stored salary answer exists.

**Reported problem**

- Live run (2026-12-01), job "Manager - Data Analytics and AI" at KordaMentha,
  Sydney. The Easy Apply step asked the required `<select>` question
  *"What are your salary expectations (inclusive of superannuation) for this
  role:\*"* with the options
  `Select an option, $50,000 - $60,000, $60,000 - $70,000, $70,000 - $80,000,
  $80,000 - $100,000, $100,000 - $120,000, $120,000 - $140,000,
  $140,000 - $160,000, $160,000 - $175,000, $175,000+`.
- The agent did not answer it. The status panel showed
  `Waiting for you - I do not know 'What are your salary expectations
  (inclusive of superannuation) for this role:*' (select); answer it in the form
  on the page.` and the Task 5 banner opened, although `answers.json` already
  holds a salary answer (`120,000`).
- The stored answer is a plain number, so neither the exact store match nor the
  Task 10 option chooser maps it onto a range option.

**Scope**

- Applies to required **choice controls** — `<select>`, radio group, and
  LinkedIn's custom dropdown — whose question is a salary / pay / compensation /
  remuneration / package expectation and whose options are numeric salary
  ranges (`$A - $B`, `A–B`, `$Ak - $Bk`, `$A+`, `Under $A`, `Less than $A`,
  `More than $A`, `Above $A`, …).
- The uplift is **always +$10,000** on the stored figure, whatever the question
  says about superannuation, base, or package.
- Free-text salary inputs (text / number fields) are **out of scope** and keep
  today's behaviour (store → Task 20/25 correction → Task 5).
- No change to submission behaviour. This task never clicks
  **Submit application** on its own; Task 22's submit mode is unchanged.

**Range-matching rules**

- Parse every option into a numeric `[low, high]` range. Understand `$`,
  thousands separators, `k`/`K` (`120k` = 120,000), en/em dashes and "to".
  Ignore the placeholder (`Select an option`) and any option that is not a
  salary range.
- `A+`, `A and above`, `More than A`, `Above A`, `Over A` → `[A, ∞)`.
  `Under A`, `Less than A`, `Below A`, `Up to A` → `[0, A]`.
- Pick the option where `low <= target <= high`.
- **Shared boundary** (target equals one option's high and the next option's
  low, e.g. target 120,000 with `$100,000 - $120,000` and
  `$120,000 - $140,000`): pick the **higher** range (the one that starts at the
  target).
- Target **above every range** → pick the highest option. Target **below every
  range** → pick the lowest option.
- If the options cannot be parsed as salary ranges, or no stored salary answer
  exists, fall back to the existing path (store → Task 10 chooser → Task 31
  second look → Task 5). Never guess a salary figure that is not in
  `answers.json`.

**Dependencies**

- Task 10 answer store and option chooser (`src/tools/answers.py`,
  `src/tools/llm_answers.py`) and `data/answers.json`.
- Choice option text reading (`src/tools/choice_option_text.py`) and the
  Easy Apply fill package (`src/tools/linkedin_easy_apply_fill/`).
- Task 12's non-job-specific salary pattern
  (`src/tools/job_context_answers/filters.py`) — salary stays a factual
  question and is never LLM-generated.
- Task 24 required-answer recovery, Task 31 second look, Task 5 human prompt,
  Task 9 / 28 status panel.

**Steps**

1. **Reproduce and confirm the cause.** Feed the exact KordaMentha question and
   option list through the current store / chooser path and record where it
   falls through to Task 5. Log it as a bug in a new
   `known Bugs/task_36_bugs.md` and in `known Bugs/bug_log.md`.
2. **Detect salary-range questions.** Add a new module (for example
   `src/tools/salary_range_choice.py`) that decides whether a choice field is a
   salary question (question wording) with salary-range options (option
   parsing).
3. **Find the stored salary.** Look up the stored salary answer in
   `answers.json` (exact match for the current question first, then any stored
   salary-expectation entry such as
   `"what base salary would you accept for this role"`) and parse it to a
   number (`120,000`, `120000`, `$120k`, `120K`).
4. **Compute and select.** Target = stored salary + 10,000 (a named constant,
   e.g. `SALARY_RANGE_UPLIFT = 10_000`). Choose the option with the
   range-matching rules above and select it with the existing choice-control
   helpers. Verify the control shows the chosen option afterwards.
5. **Route it first.** Run this before the Task 10 LLM chooser for salary-range
   choice fields, so no LLM call is made and the Task 5 banner is not shown.
6. **Record provenance.** Record on the `FormField` and in the run log
   `answered_by = "answers"` (or the existing store marker) with
   `answer_source = "salary_range"`, and show it in the Task 9 status line, for
   example
   `Answered 'What are your salary expectations…' - '$120,000 - $140,000'
   (stored salary 120,000 + 10,000 = 130,000)`.
7. **Do not persist the chosen range.** Do not write the range option back into
   `answers.json` or `derived_answers.json`; the stored salary figure stays the
   single source of truth and the range is recomputed per form.

**Acceptance criteria**

- In a live LinkedIn run, the KordaMentha-style salary dropdown is filled
  automatically with `$120,000 - $140,000` (stored 120,000 + 10,000 = 130,000)
  and the Task 5 "does not know this answer" banner does **not** appear for it.
- Unit tests cover: the exact KordaMentha option list → `$120,000 - $140,000`;
  `k` / dash / "to" / `+` / "Under" option formats; shared-boundary choice of
  the higher range; target above all ranges → top option; target below all
  ranges → bottom option; unparseable options and missing stored salary → the
  existing path; free-text salary inputs unchanged; radio-group salary ranges.
- `answers.json` and `derived_answers.json` are not changed by this task.
- The Task 9 panel shows the chosen range and how it was derived.
- The application is not submitted by this task.

**Notes**

- Put the new logic in a new module and keep every file under the 415-line
  limit (`AGENTS.md`).
- **Interrelated updates required:** the Easy Apply fill routing that calls the
  new module, the status/presentation line, `FormField` provenance if a new
  `answer_source` value is added, Task 24 recovery (so a salary-range
  validation error re-uses this rule), `README.md`, and the affected unit tests
  (`monkeypatch` targets included).
- **Live verification required** per `AGENTS.md`: run the real LinkedIn flow
  (with `DEFAULT_SEARCH_QUERY`) and confirm in the browser that a salary-range
  dropdown is filled with the expected range. Do not mark this task done until
  the user confirms it.
