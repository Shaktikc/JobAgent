# JobAgent

**An AI-powered LinkedIn Easy Apply assistant.** It searches for jobs, picks the
resume that fits best, and fills out the application in a real browser — and it
can submit automatically when you ask it to.

**The problem:** I was spending more than an hour every day just applying for
jobs on LinkedIn — opening postings, re-reading descriptions, choosing a resume,
and filling the same Easy Apply forms over and over. So I built this agentic AI
system to take over the repetitive work: searching, resume matching, form
filling, and — when you enable it — submission too. Manual review remains the
default; automatic submission is opt-in per run.

Built with [LangGraph](https://langchain-ai.github.io/langgraph/),
[browser-use](https://github.com/browser-use/browser-use) for CDP automation,
[Playwright](https://playwright.dev/) for Chromium setup, and
[OpenRouter](https://openrouter.ai/) for LLM access.

> **Status:** I am actively developing JobAgent and working to fix known bugs.
> The core features have been tested and are working, but the app is still
> under development. LinkedIn changes its UI often, so the agent discovers each
> Easy Apply form at runtime instead of relying on fixed steps or selectors.

**Next planned improvement:** I plan to integrate
> [LangSmith](https://www.langchain.com/langsmith-platform) to trace agent steps
> and LLM calls, debug failures, evaluate prompt and model changes, and monitor
> latency, token usage, and costs. This will help me test improvements and catch
> regressions as JobAgent develops.
>
> **Development tasks:** The [`task/` folder](task/task.md) documents the tasks
> I worked through step by step to develop these features. A task marked
> **🟡 In progress** means I have not yet finished thoroughly testing and
> reviewing its code. Even if the implementation is in place, it stays in
> progress until I have verified that it works.
>
> **Job search at startup:** interactive browser runs ask what job to search
> for, then the date range. Enter keeps **"AI engineer"**. Whitespace is
> normalized while your wording and capitalization are preserved. `--query`
> skips only the query question; `--date-range` skips only the date question.
> Dry runs, non-interactive runs, and maintenance modes do not ask for a query.
> EOF/Ctrl+C at the query question also uses the default. Example:
> `uv run jobagent --no-dry-run --query "data analyst"`.
>
>

## Why it's interesting

JobAgent uses a **hybrid automation approach**. Asking a browser agent to reason
through every click and keystroke adds latency and consumes LLM tokens. The
hybrid design keeps repetitive browser actions deterministic and reserves LLM
calls for focused tasks, reducing the need for model calls during navigation.
JobAgent splits the work:

- **Deterministic browser automation.** I use the Playwright CLI to install
  Chromium. At runtime, JobAgent reads the controls on each Easy Apply step
  and uses browser-use over the Chrome DevTools Protocol (CDP) to fill fields
  and click buttons. For example, the resume picker can appear on different
  steps across jobs. When JobAgent finds it, the same selection logic runs
  wherever it appears.
- **LLMs handle focused tasks:** resume profiling and selection, matching or
  deriving supported answers, answering job-specific questions, and self-healing
  through the optional OpenCode repair hook.
- **Your answers become reusable memory.** When JobAgent asks you a question,
  the application saves your completed answer in `data/answers.json`. When the same or a
  similar question appears later, the LLM can reuse the relevant stored answer.
  If it cannot find or derive a supported answer, it asks you in the browser.
- **Focused LLM tasks improve reliability.** Resume matching, answer selection,
  and self-healing have separate responsibilities and task-specific context.
  You can configure different models for these purposes, keeping each focused
  on its own task to support better resume matches and more accurate answers.
  Resume matching and answer selection use the general model when no override
  is configured; this design reduces hallucination risk rather than guaranteeing
  error-free output.

## Highlights

- **Grounded answers reduce hallucinations.** Answer selection uses stored
  facts and cites the keys it used; job-specific answers use your resume and
  the job description as evidence.
- 🔎 Searches LinkedIn (using its AI job search when available) and applies the
  **Easy Apply** + **date posted** filters.
- 📄 Profiles every resume with an LLM and applies only when the match is
  **strong** (strict mode is the default).
- 🧠 Fills dynamic, multi-step Easy Apply forms: text, selects, radios,
  checkboxes, resume attachment, and validation errors.
- 💬 Answers unknown required questions through an in-page banner, then stores
  the answer for future runs.
- 🚀 **Manual or automatic submission** — review and submit yourself, or let the
  agent submit a fully validated application once and verify LinkedIn's
  confirmation.
- ✍️ Answers job-specific free-text questions ("Why do you want to work here?")
  from the current job description and your resume, with cited evidence.
- 🖥️ Shows the **latest agent/LLM log line** in a live status panel on LinkedIn,
  replacing the previous line in place. LLM activity is purple and waiting for
  you is amber. Panel text collapses whitespace, redacts obvious credentials,
  and is capped at 280 characters; terminal output stays unchanged. Task 28
  supersedes Task 9's earlier CLI-only treatment of technical log details.
  Visible browser sessions fit the actual window so the panel stays above the
  window edge when resized. Viewport width/height settings control the initial
  visible window size; headless sessions retain a fixed viewport.
- **Self-healing through loop engineering:** LinkedIn's Easy Apply fields,
  controls, and steps vary between jobs. The optional recovery loop can attempt
  corrections to the agent's automation code when the OpenCode repair hook is
  configured. See [Self-healing](#self-healing) for the repair loop and setup.
- Repeats for the next unapplied job, skipping jobs already marked
  **Applied** and paginating when a page is exhausted.
- 🧪 Runs end-to-end in **dry-run** mode with no browser and no network.

## What's new

### New features

- **Job-specific answers with a second read (Task 12).** Free-text questions
  about the role or employer ("Why are you interested in this role?") are
  answered from the current job description and the selected resume. If the
  first answer fails its evidence check, the model re-reads both sources once
  before asking you, and the reason for the first rejection is kept.
- **Motivation / fit questions are always answered (Task 35).** Required
  free-text questions such as "What motivated you to apply to <company>, and how
  do your skills and experience align with the role and our firm values?" are
  answered from the current job description, your selected resume, and your own
  relevant stored answers ("About me", summary, cover letter, earlier motivation
  answers). If no grounded answer survives the evidence checks, the LLM writes
  its best answer instead of asking you. That answer must name the current
  company, include no numbers missing from your sources, and use no placeholders.
  The status panel labels it `best answer from …`. Factual questions (salary,
  notice period, location, visa, years of experience) and choice controls are
  never best-guessed. When `AUTOJOB_LLM_MODEL` is unset, this path uses the
  answers model (startup log: `task12/35=<model>`).
- **Salary-range dropdowns use your stored salary + $10k (Task 36).** When a
  salary question offers ranges (`$100,000 - $120,000`, `$120,000 - $140,000`,
  …, `$175,000+`), the agent takes your stored salary from `data/answers.json`
  (for example `what base salary would you accept for this role: 120,000`),
  adds $10,000, and picks the range that contains the result (130,000 →
  `$120,000 - $140,000`). No LLM call is needed. A result on a shared boundary
  picks the higher range; one outside every range picks the nearest. Free-text
  salary fields work as before, and the chosen range is never saved back.
- **Session AI usage in the browser (Task 30).** The status panel shows jobs
  scanned, applications submitted, tokens used, and the estimated USD cost for
  the current session. See [Session AI usage](#session-ai-usage-task-30).
- **A second look before asking you (Task 31).** Before the in-browser banner
  opens, the agent checks `data/answers.json` for an exact match and, if
  needed, asks the answer model to re-read the store once. You are asked only
  when both attempts find nothing.
- **Company blacklist (Task 32).** Postings from companies you list are skipped
  before resume matching or Easy Apply. See
  [Blacklisted companies](#blacklisted-companies).
- **Crash logs (Task 33).** Every crash writes a redacted bundle (report,
  traceback, state, run log, page evidence) to `data/crash_logs/`, and every run
  keeps a timestamped terminal log. See [Crash logs](#crash-logs).
- **Diverting pop-ups are dismissed (Task 34).** When LinkedIn shows a pop-up
  that pulls the agent away from the current application, such as "This job may
  not be the best fit", the agent clicks **Continue applying** or closes it,
  reopens Easy Apply for the same job if needed, and keeps filling. It never
  clicks **Explore more jobs** or a suggested job.
- **"Job search safety reminder" no longer stalls the run.** The agent closes
  the reminder and skips that job.
- **The apply loop keeps going.** A job whose Easy Apply form will not open, or
  that finishes without the selected resume attached, is skipped and the scan
  moves on to the next job instead of ending the run.
- **Safer Next/Submit clicks.** Before clicking, the agent closes a
  "Save this application?" prompt with its own Dismiss control, scrolls the
  button into view, and checks that nothing covers it.
- **Formatted numbers are retried as plain digits.** When LinkedIn rejects an
  answer such as `120,000` as invalid, the agent re-enters it as `120000`.

### Bugs fixed

| ID | What went wrong | Fix | Status |
| --- | --- | --- | --- |
| BUG-127 | A city suggestion was counted as filled before it was selected, so the contact step never advanced | Wait for the matching suggestion and click it; report a fill failure on timeout | 🟢 Fixed |
| BUG-128 | A missing résumé attachment ended the whole job scan | Treat it as a per-job skip and continue with the next job | 🟢 Fixed |
| BUG-129 | "Job search safety reminder" after Easy Apply stalled the run | Close the reminder with its ✕ and skip the job | 🟢 Fixed (live re-check pending) |
| BUG-130 | An Easy Apply form that would not open ended the apply loop | Skip the job and continue at the next one; session-level failures still stop the run | 🟢 Fixed |
| BUG-132 | A Next click at the dialog edge opened "Save this application?" and blocked the form | Dismiss the prompt, scroll the button into view, and hit-test it before clicking | 🟢 Fixed |
| T12-001, T12-002 | A job-context answer's rejection was lost, and the human was asked before a second read of the sources | Record the rejection before prompting; allow one tracked re-read of the resume and job description | 🟢 Fixed |
| T30-001 – T30-004 | Session metrics could target a stale page, and the fallback pricing file was ignored by Git | Rebind the metrics publisher with the page; un-ignore `data/model_pricing.json` | 🟢 Fixed |
| T31-001 – T31-003 | Answers already in the store, and explicit "no" answers to single checkboxes, still reached the banner | One bounded second look on both fill paths; recognise negative single-checkbox answers | 🟢 Fixed |
| T34-001, T34-002 | The Easy Apply form itself was mistaken for a pop-up and closed; close actions were logged as "X" | Recognise "Apply to …" dialogs as the form; log the control's `aria-label` | 🟢 Fixed |
| T36-001 | A salary-range dropdown went to the human although a salary was stored | Pick the range that contains the stored salary + $10,000 | 🟢 Fixed (live check pending) |
| BUG-131 | A long form ran out of walk steps on the Submit page | Always prefer an enabled Submit button; raise the step cap to 20 | 🔴 Open (fix in place, live check pending) |
| BUG-133 | A salary of `120,000` was rejected as "Invalid input" | Retry a rejected formatted number as plain digits | 🔴 Open (fix in place, live check pending) |

Every bug, with its root cause and evidence, is tracked in the
[bug log](known%20Bugs/bug_log.md).

## How it works

```
START → ingest → browse → match → fill → await_submit → next_job → … → cleanup → verify → END
```

![Graph diagram](docs/graph.png)

> Regenerate it with
> `python -m src.visualize --out docs/graph.png --mermaid-out docs/graph.mmd`.

1. **Validate** — checks the LinkedIn URL, search query, date range, and
   submission mode.
2. **Browse** — opens Chromium and waits for you to log in (it never types
   credentials). It then searches for jobs, applies the Easy Apply filter, and
   selects **Past 24 hours** or **Past week**. Already-applied cards are skipped,
   whole pages of applied jobs are paginated through, and when one date range is
   exhausted the agent falls back to the other.
3. **Match** — builds an LLM profile for each resume in `resumes/`, rates every
   candidate against the job, and picks the best one. In strict mode the job is
   only opened when the match is `strong`; otherwise it is skipped cleanly
   without ever opening the form.
4. **Fill** — walks the Easy Apply form step by step. Required (`*`) questions
   are answered from `data/answers.json`; the LLM may copy a stored answer or
   derive one the store entails. Job-specific questions use the job description
   and selected resume, with one focused re-read if the first context answer fails
   its evidence check. Before asking you, an unresolved store lookup checks the
   exact normalized question and, if needed, asks the configured answer model
   to re-read the current store once. You see a banner if the question stays unresolved.
   The agent attaches the resume and advances multi-step forms. A pop-up that
   diverts from the current application is dismissed, and filling continues for
   the same job.
5. **Submit** — before the browser launches (after the date-range question), you
   choose **manual** (default) or **automatic** submission for the whole run;
   `--submission-mode manual|auto` skips the question. In manual mode the browser
   stays open on the terminal step for you to review and submit. In automatic
   mode, the agent re-checks required answers and native validation, requires one
   enabled **Submit application** control on the terminal step, clicks it once,
   and waits up to
   `AUTOJOB_SESSION_AUTO_SUBMIT_TIMEOUT_SECONDS` (default `30`) for a **new**
   confirmation — "Your application was sent…", "Application sent", "Done", or
   the job's card flipping to **Applied**. A missing confirmation or ambiguous
   control stops with `needs_review` and leaves the browser open for manual
   review; the click is never retried, including through self-healing. Diagnostic
   evidence is saved under `data/debug/task22/`. The chosen mode survives the
   next-job loop and self-healing recovery.
6. **Repeat** — returns to the results, opens the next unapplied Easy Apply job,
   and runs the loop again. Stops after `AUTOJOB_SESSION_MAX_JOBS` submissions
   when a positive cap is configured. The default is unlimited. A form that finishes
   without attaching the selected resume is skipped and the scan continues.
7. **Cleanup & verify** — releases the session but leaves the Chromium window
   open so you can inspect it, then validates the run.

## Safety and guardrails

- **The browser is opt-in.** Nothing launches without `--no-dry-run`.
- **Human login gate.** A real run pauses until you log in; credentials are never
  read, typed, or stored.
- **Manual submission is the default.** Automatic submission must be chosen
  explicitly at startup or with `--submission-mode auto`, and it only clicks
  **Submit application** once a fully completed, validated form reaches its real
  terminal step. It then requires a fresh site confirmation before recording the
  application; an uncertain result stops for manual review instead of retrying.
- **No invented answers.** LLM answers must cite stored keys or evidence from the
  job description/resume. The second look accepts only answers that fit the current
  control. Derived store answers go in the derived cache. For an unresolved job-specific
  question, the model re-reads the current job description and selected resume once
  before prompting you. Both context attempts require evidence from the current sources.
  The one exception is Task 35. A free-text motivation / fit question that still has
  no grounded answer gets the LLM's best answer, limited to facts in your resume and
  stored answers, rather than being left blank. It is recorded as `best answer` in the log.
- **Resumes are read-only.** The agent never renames, edits, or overwrites them.
  The one exception is the intake folder, where a fully described resume is moved
  into the pool without changing its bytes.
- **Nothing is submitted during recovery.** Self-healing stops at the review step.
- **Failure evidence is saved** (screenshot + URL) under `data/debug/`.

> ⚠️ **Use responsibly.** Automating LinkedIn may violate its User Agreement and
> could affect your account. This project is shared for personal/educational use.
> Review every application and use it at your own risk.

## Requirements

- Python 3.11 or 3.12
- [uv](https://docs.astral.sh/uv/)
- Optional: [OpenCode](https://opencode.ai/) CLI, only if you enable the
  self-healing repair hook

## Quick start

```bash
# 1. Install the core dependencies (no browser yet)
uv sync

# 2. Create your local environment file (optional; defaults are safe)
cp .env.example .env

# 3. Create the resumes folder in the project root (if it does not exist)
mkdir resumes
# Copy your resume files into resumes/ (see "Adding your resumes" below)

# 4. Validate the whole graph offline
uv run jobagent --dry-run

# 5. For a real run, install the browser layer once
uv sync --extra browser
uvx playwright install chromium

# 6. Launch the agent
uv run jobagent --no-dry-run
```

On the first real run, log in to LinkedIn in the Chromium window that opens. The
persistent profile in `data/profile` keeps you logged in for later runs.

### Adding your resumes

1. Create a folder named `resumes` if it does not already exist.
2. Copy one or more of your existing resumes directly into that folder. Supported
   formats are `.pdf`, `.docx`, `.txt`, and `.md`. Use a PDF with selectable text;
   the current PDF reader extracts text and does not perform OCR on scanned images.

For example:

```text
JobAgent/
  resumes/
    software_engineer.pdf
    data_analyst.docx
```

Use descriptive filenames to make your resumes easy to identify. The matcher
reads their contents, builds LLM profiles, and selects the best match for each
job; it does not choose by filename alone. Keep the initial files directly in
`resumes/`, since the resume pool does not scan nested folders. Configure your
LLM API key and model as described in [Configuration](#configuration) before a
real matching run. The offline dry run does not profile your resumes.

To add a resume later, create `resumes/new/` if needed and copy the new file
there. This is a special intake folder: the next matching run describes the
resume and moves it into `resumes/` without changing its contents. You can also
process the intake folder immediately:

```bash
uv run jobagent --describe-new-resumes
```

If profiling fails, the file stays in `resumes/new/` so you can fix the reported
error and retry. This command processes the intake folder, not files already
in the main resume pool.

To use a different resume folder, pass `--resumes-dir /path/to/resumes` or set
`AUTOJOB_RESUMES_DIR` in `.env`. Its intake folder defaults to `new/` inside that
folder unless `AUTOJOB_NEW_RESUMES_DIR` is explicitly configured.

## Configuration

Copy `.env.example` to `.env` and set at least an API key and a model. Any
OpenAI-compatible endpoint works via `AUTOJOB_LLM_BASE_URL`.

```env
OPENROUTER_API_KEY=sk-or-...
AUTOJOB_LLM_MODEL=xiaomi/mimo-v2.6-pro       # general-purpose
AUTOJOB_RESUME_LLM_MODEL=                    # optional: resume matching
AUTOJOB_ANSWERS_LLM_MODEL=                   # optional: answer selection
```

Task-specific model overrides are independent: a resume override never changes
answer selection, the general model, or the self-healing agent. The startup log
prints the model used for each purpose.

### Useful variables

| Variable | Default | Purpose |
| --- | --- | --- |
| `AUTOJOB_RESUMES_DIR` | `./resumes` | Resume pool |
| `AUTOJOB_NEW_RESUMES_DIR` | `./resumes/new` | Intake folder for new resumes |
| `AUTOJOB_DATA_DIR` | `./data` | Browser profile, answer stores, debug output |
| `AUTOJOB_SESSION_REQUIRE_RESUME_MATCH` | `true` | Apply only on a strong resume match |
| `AUTOJOB_SESSION_MAX_JOBS` | `0` | Max submissions per run (`0` = unlimited) |
| `AUTOJOB_SESSION_ASK_HUMAN` | `true` | Prompt in-browser for unknown answers |
| `AUTOJOB_SESSION_HEADLESS` | `false` | Run Chromium without a visible window |
| `AUTOJOB_SESSION_KEEP_OPEN_TIMEOUT_SECONDS` | `1800` | How long to leave the browser open at the end |
| `AUTOJOB_SESSION_AUTO_SUBMIT_TIMEOUT_SECONDS` | `30` | Wait for automatic-submission confirmation |
| `AUTOJOB_SELF_HEAL_ENABLED` | `true` | Recover structural Easy Apply failures |
| `AUTOJOB_SELF_HEAL_REPAIR_COMMAND` | unset | Optional OpenCode repair hook |

The full list, with comments, lives in [`.env.example`](.env.example).

### The answer store

Auto-answered questions come from `data/answers.json`. Keys are questions and
values are answers, written by you or by the in-browser prompt:

```json
{
  "phone number": "+61 400 000 000",
  "are you authorised to work in australia": "Yes",
  "years of experience": "5"
}
```

The LLM matches questions by meaning, may derive an answer the stored facts
entail, and always records the source keys it used. Derived answers are cached
separately in `data/derived_answers.json`, so `answers.json` stays
human-confirmed. Job-specific free-text answers are generated per job and never
written to either file.

### Blacklisted companies

List companies you never want to apply to in
[`blacklist company/companies.json`](blacklist%20company/companies.json) as a
JSON list of names, each written exactly as LinkedIn shows it:

```json
["Acme", "Globex Corp"]
```

Matching is on the **whole** name, ignoring case and extra whitespace: `Acme`
skips ` ACME ` but not `Acme Labs`, so add each variant you want skipped as its
own entry. Blank names are ignored.

The list is read once at the start of a run. Blacklisted postings are skipped on
every results page and date range before resume matching or Easy Apply, logged
as `Task 32: ... blacklisted company ...`, and never counted as applications. An
empty list (`[]`), empty file, or missing file skips nothing; a file that exists
but cannot be read, is not valid JSON, or is not a list of names stops the run
before any job is processed.

## CLI

```bash
# Offline wiring check (default)
uv run jobagent --dry-run

# Real run: asks for date range and submission mode
uv run jobagent --no-dry-run
uv run jobagent --no-dry-run --date-range week
uv run jobagent --no-dry-run --query "software engineer" --resumes-dir ./resumes

# Skip the submission prompt
uv run jobagent --no-dry-run --submission-mode auto
uv run jobagent --no-dry-run --submission-mode manual

# Resume intake, profile cleanup, raw JSON output
uv run jobagent --describe-new-resumes
uv run jobagent --clean-profile
uv run jobagent --json
```

`--date-range` accepts `24h`/`past_24_hours` or `week`/`past_week`. When omitted,
an interactive terminal asks which range to scan first (default: **Past 24
hours**). Non-interactive runs use that default. When the chosen range is
exhausted, the agent falls back to the other one.

Exit code is `0` only when all acceptance criteria pass.

The graph is also discoverable by LangGraph Studio:

```bash
uv run langgraph dev
```

## Self-healing

### Loop engineering

> **Adapting to dynamic Easy Apply forms:** LinkedIn's fields, controls, and
> steps vary between jobs. I built an optional self-healing loop to recover
> from structural failures and attempt corrections to the agent's own
> automation code when the repair hook is configured.
>
> **Capture → Diagnose and repair → Test → Reload → Retry**
>
> Code repair requires the **OpenCode repair hook**; enabling recovery alone
> does not enable code changes. If the loop cannot recover within its attempt
> limit, it stops and preserves the evidence for review.

When a fill stops for a structural reason (no resume control, a step that won't
advance, a missing button, an exception), the agent:

1. captures a screenshot, DOM excerpt, visible text, console lines, form state,
   and the exception under `data/debug/self_healing/`;
2. writes a deduplicated `BUG-NNN` entry to the bug log;
3. closes the failed browser and reopens the exact job URL in a fresh session;
4. clicks **Easy Apply** and re-fills the same job — never submitting;
5. stops after `AUTOJOB_SELF_HEAL_MAX_ATTEMPTS` (default `3`) and preserves the
   evidence.

An optional repair hook can hand the bundle to the OpenCode agent, run its
tests, and reload the browser/fill modules before retrying:

```env
AUTOJOB_SELF_HEAL_ENABLED=true
AUTOJOB_SELF_HEAL_REPAIR_COMMAND=uv run python scripts/self_heal_repair.py
AUTOJOB_SELF_HEAL_TEST_COMMAND=uv run pytest -q
```

The repair agent uses `AUTOJOB_SELF_HEAL_REPAIR_MODEL` (default
`deepseek/deepseek-v4.1-flash-1017`) and never falls back to the general model.

## Crash logs

Every crash writes one bundle to `data/crash_logs/<UTC timestamp>-<id>/`. This covers
an uncaught exception, a node crash that self-healing could not recover, a `cleanup`
crash, an interrupted automatic submission, a startup/CLI failure, a background
task/thread/unraisable error, Ctrl+C, and a run that ends `failed`/`needs_review`.
The terminal prints one `crash log   : <path>` line, and the error message and exit
code stay the same as before.

| File | Contents |
| --- | --- |
| `report.md` | Human-readable summary (start here) |
| `crash.json` | Structured record: exception chain, frames, job, state, settings, browser, self-healing link |
| `traceback.txt` | Full traceback with chained causes |
| `state.json` | Latest graph state (redacted, clipped to 2 MB) |
| `run.log` | Last 500 run-log lines at the crash |
| `env.json` | Python/platform, git commit, argv, cwd, redacted settings |
| `screenshot.png`, `dom.html`, `page.txt`, `console.log` | Only when a live page existed |

- `data/crash_logs/index.json` lists every crash, one row each. It is append-only.
  If it becomes unreadable, it is renamed to `index.corrupt-<UTC>.json`.
- `data/logs/run-<UTC>-<pid>.log` holds every terminal line (stdout and stderr) with
  a timestamp. Each run gets one file, capped at 25 MB.
- If self-healing already captured the page, the crash bundle links that
  bundle and bug id instead of copying them. A recovered crash writes no crash bundle.
- Secrets (API keys, tokens, passwords, cookies) and sensitive form answers are
  redacted. Bundles are never printed. Everything under `data/` is local and
  git-ignored.

```env
AUTOJOB_CRASH_LOG_ENABLED=true        # false turns crash bundles off
AUTOJOB_CRASH_LOG_RUN_LOG=true        # false: no run-log file / stdout tee
AUTOJOB_CRASH_LOG_INCLUDE_LOCALS=false # true: project-frame locals (redacted, 1,000 chars)
AUTOJOB_CRASH_LOG_MAX_BUNDLES=0       # >0 keeps only the newest N bundles
AUTOJOB_CRASH_LOG_MAX_DAYS=0          # >0 prunes bundles older than N days
```

## Session AI usage (Task 30)

The bottom-left status panel labels its metrics **Current session info** and shows
only total scanned, submitted, tokens used, and estimated USD cost. Calls spent on
skipped, discarded, or failed applications remain included. Confirmed submissions
capture a snapshot internally; the browser displays the live session totals only.
Missing usage is marked `(partial)` and missing usage or pricing makes cost unknown.

Prices are fetched once from https://openrouter.ai/api/v1/models, then fall back to
`data/model_pricing.json`. Edit that file with public USD prices per million tokens;
`null` means unknown and zero means free. Cached input uses the cached rate when
available, otherwise the standard input rate. These are estimates, not an invoice.
Repair subprocess JSON usage is included when reported; unreported usage is excluded
from the totals. The runtime currently supports one active agent session.

Task 30 also shows **Scanned** and **Submitted** counts beside the session usage.
Scanned counts distinct jobs the agent attempts to open for evaluation, including
later skips, discards, and failures, but excluding cards already marked Applied.
Submitted counts only confirmed submissions, once per job. Stable LinkedIn job IDs
prevent duplicate counts on repeated scans; when unavailable, the fallback uses the
results URL and card key. Both counts are frozen with the submission snapshot and
reset at the next session. Token totals remain session totals, not per-job charges.

## Project layout

```
src/
  configuration.py    Typed settings from AUTOJOB_* variables
  graph.py            LangGraph assembly
  nodes/              Graph nodes: ingest, browse, match, fill, submit loop, cleanup, verify
  state/              Shared state models
  date_range*.py      Past 24 hours / Past week selection
  main.py             CLI entry point
  tools/
    browser/          browser-use wrapper, sessions, CDP primitives
    linkedin*.py      LinkedIn search, filters, job selection, pagination, apply loop
    linkedin_easy_apply_fill/
                      Dynamic Easy Apply form discovery and filling
    linkedin_best_matching_resume/
                      Job description reading + resume matching
    resume_descriptions/
                      LLM resume profiles, match prompts, versioned store
    llm_answers.py    Grounded answer selection from the store
    llm_answer_reasoning.py
                      Match-or-derive logic with source citations
    job_context*.py   Per-job context for free-text answers
    linkedin_ask_human/
                      In-browser question banner and answer capture
    self_healing/     Failure evidence, bounded recovery, optional repair hook
scripts/              Self-healing repair wrapper
resumes/              Resume pool (.pdf, .docx, .txt, .md)
resumes/new/          Intake folder for new resumes
tests/                Unit tests + opt-in live browser tests
```

## Testing

```bash
uv run pytest -q        # fast, offline tests
uv run ruff check .     # lint
```

Live browser tests under `tests/integration/` are opt-in and use a real Chromium
session.

## Troubleshooting

- **"another browser is already using the JobAgent profile"** — a previous
  run still owns `data/profile`. Close that window or run
  `uv run jobagent --clean-profile`. Only browsers using the dedicated profile are
  closed; your normal Chrome is untouched.
- **"Browser process … exited before CDP became available"** — a crashed run
  left a stale single-instance lock. The next launch clears it automatically. If a
  live browser still holds the profile, close it or use `--clean-profile`.
- **"I/O operation on closed pipe" after a run** — a harmless Windows asyncio
  shutdown message from the browser subprocess; the CLI filters it.

## Further reading

- [Submission modes and verification](docs/task22-submission.md)
- [Required-answer recovery](docs/task24-required-answer-recovery.md)
- [Answer type conversion](docs/task25-answer-type-conversion.md)
- [Validation recovery](docs/task20-validation-recovery.md)
- [Answer completion feedback](docs/task26-answer-completion.md)
- [Resume matching verification](docs/task16-verification.md)

The `autojob` command remains available as an alias. Existing `AUTOJOB_*`
settings remain supported.
