# Task 8 — Application loop bugs

### BUG-128 — A missing résumé attachment ended the job scan

- **Symptom:** The run ended with “resume was not attached” after filling one posting and left later jobs unprocessed.
- **Root cause:** The fill node added a run-wide error for the missing attachment. The graph routed directly to cleanup. A separate default also capped successful runs at 35 submissions.
- **Fix:** Record the missing attachment as a per-job skip, exclude the posting on subsequent scans, and reuse the existing form-close and next-job path. The default submission cap is now zero (unlimited).
- **Status:** 🟢 Fixed
- **Evidence:** src/nodes/missing_resume.py, src/nodes/fill.py, src/nodes/apply_loop.py and tests/unit/test_missing_resume_loop.py. Live LinkedIn search with a supplied missing-attachment outcome excluded unapplied posting 4491825129 and selected 4488282369. No submission attempted. Uncommitted on base 7ae0ebe.

### BUG-130 — An Easy Apply form that would not open ended the whole apply loop

- **Symptom:** The run stopped with `self-heal(open_form): caught crash - open_form: Easy Apply form did not open after the click`, `self-healing is disabled`, `cleanup: browser left open (Task 8 loop finished)`, `verify: run finished with errors`, even though there was no jobs cap and more unapplied jobs remained.
- **Root cause:** `open_form` reported a job-specific failure (form did not open, no Easy Apply button, click failed) as a run-wide `errors` entry. `_route_after_open_form` sends any error to `cleanup`, so a single stubborn job ended the loop, whether self-healing was disabled or had given up.
- **Fix:** New `src/nodes/open_form_skip.py` wraps the self-heal-guarded `open_form` node. When a job-specific failure remains after the guard and the browser session is still alive, it becomes `status="skipped"`. The posting is excluded by LinkedIn job ID (or by normalized title if there is no ID), and the graph continues at `next_job`. Session-level failures (no session, session gone, no selected job) and a closed browser still stop the run.
- **Status:** 🟢 Fixed
- **Evidence:** src/nodes/open_form_skip.py, src/graph.py, tests/unit/test_open_form_skip.py (5 tests); full unit suite passes. Uncommitted on base acdc38a.
