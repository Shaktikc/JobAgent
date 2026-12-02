# Task 35 — Always answer motivation / fit questions from the job description and stored answers (best answer, never blank)

**Status:** 🟡 In progress

**Goal:** A required free-text question about the applicant's motivation or fit
for the current job — for example **"What motivated you to apply to KordaMentha,
and how do your skills and experience align with the role and our firm
values?"** — must **always** be answered automatically. Answer it from the
**current job description**, the **stored answers** (`data/answers.json`), and
the selected resume (Task 12 context). If the LLM cannot find a fully grounded
answer, it must still write the **best reasonable answer** for the question
instead of leaving it blank and pausing for the human.

In short: a motivation / fit question never reaches the Task 5 "JobAgent does
not know this answer" banner.

**Reported problem**

- Live run (2026-12-01), job "Manager - Data Analytics and AI" at KordaMentha,
  Sydney. The Easy Apply step asked the required textarea question
  *"What motivated you to apply to KordaMentha, and how do your skills and
  experience align with the role and our firm values?"*.
- The agent did not answer it. The status panel showed
  `Waiting for you - I do not know 'What motivated you to apply to KordaMentha,
  ...' (textarea); answer it in the form on the page.` and the Task 5 banner
  *"JobAgent does not know this answer"* opened.
- This is the kind of question Task 12 was built to answer, so the job stalled
  waiting for the human on a question the agent should own.
- Likely causes (to confirm during implementation, not assumed):
  - Task 12's deterministic prefilter
    (`src/tools/job_context_answers/filters.py`, `_JOB_SPECIFIC_PATTERNS`) has
    no pattern for wording such as "what motivated you", "motivation", "why did
    you apply", "how do your skills ... align", or "firm/company values", so the
    question is not routed to the context chooser first.
  - The context fallback may have run but been rejected by Task 12's grounding
    validator (`src/tools/job_context_answers/validation.py`), for example a
    missing evidence snippet or a values claim the job description does not
    state verbatim. Task 12 then sends it to Task 5 by design.

**Scope**

- Task creation only is authorized now; implementation and runtime verification
  are pending.
- Applies to required free-text controls (text input / textarea) whose question
  asks about motivation, interest, fit, alignment of skills/experience with the
  role, or alignment with the company's values / culture / mission.
- Choice controls (radio, select, checkbox) are **out of scope**: they keep the
  existing store → Task 5 path. Prose is never filled into a choice control.
- Factual / personal questions (salary, notice period, location, visa, work
  rights, years of experience, phone, email, clearance, …) are **out of scope**:
  they must never be "best-guessed" and keep the existing store → Task 5 path
  (Task 12's `_NON_JOB_SPECIFIC_PATTERNS`).
- No change to submission behaviour. This task never clicks
  **Submit application** on its own; Task 22's submit mode is unchanged.

**Dependencies**

- Task 12's job-context path: `src/tools/job_context.py` builder and
  `src/tools/job_context_answers/` (`filters.py`, `prompt.py`,
  `validation.py`, `chooser.py`, `second_look.py`).
- Task 10 / 4.1 answer store chooser (`src/tools/llm_answers.py`,
  `src/tools/llm_answer_reasoning.py`) and `data/answers.json`.
- Task 31's second look, Task 24 required-answer recovery, Task 5 human prompt.
- Task 9 / 28 status panel and Task 30 token accounting.

**Steps**

1. **Reproduce and confirm the cause.** Feed the exact KordaMentha question
   through `looks_job_specific` and the context chooser with a captured job
   description and resume, and record whether it failed at the prefilter, the
   LLM reply, or the validator. Log the finding as a bug in
   `known Bugs/task_12_bugs.md` (or a new `task_35_bugs.md`) and in
   `known Bugs/bug_log.md`.
2. **Recognise motivation / fit wording.** Extend the job-specific prefilter so
   questions such as "what motivated you (to apply)", "your motivation for",
   "why did you apply", "how do your skills/experience align with", "align with
   our values / culture / mission", "what excites you about", and
   "interest in this role/company" are routed to the job-context path first.
   Keep the non-job-specific exclusions winning over these patterns.
3. **Use the stored answers as an extra source.** Give the job-context prompt
   the relevant human-confirmed entries from `data/answers.json` (for example an
   earlier "why do you want to work here" / "about you" / career-goal answer) as
   a third source alongside the job description and resume, so the answer
   reuses the applicant's own voice and facts. The current job's company name
   and role must come from the current job description, never from a stored
   answer written for another company.
4. **Grounded answer first.** Keep Task 12's grounded answer and validation as
   the first attempt (evidence from the job description / resume / stored
   answers).
5. **Best-answer fallback instead of Task 5.** When the grounded attempt is
   unknown or rejected for an in-scope motivation / fit question, make one
   "best answer" LLM call that must still produce a concise, first-person,
   professional answer that:
   - names the company and role from the current job description;
   - refers only to skills/experience present in the resume or stored answers
     (no invented employers, numbers, credentials, or achievements);
   - may speak generally about the company's work/values as described in the
     job description, without quoting values that are not there;
   - is 2–5 sentences, at most the textarea's limit (default 1,200 characters).
   Run a light safety validation on it (non-empty, length cap, no placeholders
   like `[company]`, no numbers absent from the sources, company name present,
   not a restatement of the question). Only if even this fallback fails (no LLM
   configured, API error, or the light validation fails) does the question go to
   Task 5 as today.
6. **Record provenance.** Record the answer on the `FormField` and in the run
   log with `answered_by = "llm"`, `answer_source` (for example
   `"job_description+answers"` or `"best_answer"`), and a flag showing whether
   it was grounded or a best-answer fallback. Show it in the Task 9 status line,
   for example
   `LLM: answered 'What motivated you to apply to KordaMentha…' - '<preview>'
   (best answer from the job description + your stored answers)`.
7. **Do not persist generated answers.** Like Task 12, never write these
   generated answers into `data/answers.json` or `data/derived_answers.json`;
   they are recomputed per job. A human-confirmed exact entry in
   `answers.json` for the same question still wins.
8. Count the extra LLM call in Task 30's token/cost total.

**Acceptance criteria**

- In a live LinkedIn run, the KordaMentha-style question ("What motivated you to
  apply to <company>, and how do your skills and experience align with the role
  and our firm values?") is filled automatically, names the current company, and
  the Task 5 "does not know this answer" banner does **not** appear for it.
- The answer draws on the current job description and the stored answers /
  resume, and the Task 9 panel shows which sources were used and whether it was
  a grounded answer or a best-answer fallback.
- When no grounded evidence is found, the best-answer fallback still fills a
  sensible, non-empty, first-person answer within the length limit.
- A factual / personal question (salary, notice period, location, visa, years of
  experience, etc.) is never best-guessed and still uses the store or Task 5.
- Choice controls are never filled with prose.
- An exact human-confirmed `answers.json` entry still wins and is never
  overwritten; `answers.json` and `derived_answers.json` are unchanged by
  generated answers.
- With no LLM configured or on an API error, behaviour falls back to Task 5
  without crashing the fill.
- The application is not submitted by this task.

**Notes**

- **This intentionally relaxes Task 12's "never guess / send ungrounded
  job-specific questions to Task 5" rule**, but only for in-scope motivation /
  fit free-text questions. With the user's approval (2026-12-01), Task 12's and
  Task 31's notes now state this as a **Task 35 exception** to that rule.
- Put the new logic in new modules (for example
  `src/tools/job_context_answers/best_answer.py` for the fallback prompt and its
  light validation, and the stored-answers source selection in its own module).
  Keep every file under the 415-line limit.
- **Interrelated updates required:** `filters.py` patterns, `prompt.py` (stored
  answers as a source), `chooser.py` routing (grounded → best answer → Task 5),
  `validation.py` (light validation path), `presentation.py` (status line),
  `src/state.py` `FormField` provenance fields if a new flag is added, Task 31's
  second-look path, `README.md`, and the unit tests that cover the Task 12
  chooser (`monkeypatch` targets included).
- **Tests:** unit tests for the new prefilter wording (positive and negative
  cases, including the exact KordaMentha question), stored-answers source
  selection, grounded-first routing, best-answer fallback, its light validation
  rejections, factual-question exclusion, choice-control exclusion, and
  no-LLM / API-error fallback to Task 5.
- **Live verification required** per `AGENTS.md`: run the real LinkedIn flow
  (with `DEFAULT_SEARCH_QUERY`) and confirm in the browser that a motivation /
  fit question is filled without the Task 5 banner. Do not mark this task done
  until the user confirms it.
- Prompts and logs must not contain credentials, and the full resume text must
  not be written to the log.
