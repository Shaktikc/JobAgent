# Task 12 bugs

## T12-001 - Lost reason for a job-context handoff

- **Symptom** The CORTO skip record shows an automatic attempt and a human prompt for "Why are you interested in this role?" but gives only the human skip reason.
- **Root cause** The required-answer tracker recorded that the chooser ran and discarded its rejection rationale.
- **Fix** Save Task 12's rejection in the attempt before prompting. Keep the human outcome separately. Clarify how the model can ground a role-interest answer in a job responsibility and relevant resume experience.
- **Status** 🟢 Fixed
- **Evidence** `src/tools/linkedin_validation/required_answers.py`, `tests/unit/test_task12_handoff.py`, and `tests/integration/test_job_context_live.py`. The original model rejection cannot be recovered from the historical journal. Live CORTO review: `data/debug/task23/20261123T064038Z/verification.json`. Commit: uncommitted.

## T12-002 — A first context miss immediately prompted the applicant

- **Symptom** A required role-interest question reached the human after a single rejected context answer, even when the current sources supported a response.
- **Root cause** The shared attempt tracker returned immediately on a job-context rejection.
- **Fix** Before the banner, allow one timed, tracked re-read of the selected resume and current job description. Validate its evidence and retain the reason for the first rejection.
- **Status** 🟢 Fixed
- **Evidence** `src/tools/job_context_answers/second_look.py`, `tests/unit/test_task12_second_look.py`, and `scripts/verify_task12_second_look.py`. CORTO’s live role-interest field accepted a second-look answer citing both sources after a forced first miss, with zero prompts. Commit pending.

## T12-003 — Motivation / values questions were not recognised as job-specific

- **Symptom** On 2026-12-01 the KordaMentha Easy Apply step asked "What motivated you to apply to KordaMentha, and how do your skills and experience align with the role and our firm values?*" (required textarea). The agent showed "JobAgent does not know this answer" and waited for the human.
- **Root cause** Task 12's deterministic prefilter (`_JOB_SPECIFIC_PATTERNS`) had no pattern for "what motivated you", "why did you apply", "how do your skills/experience align", or "our firm/company values". The question was never routed to the job-context path first. Any ungrounded job-specific answer then went straight to Task 5.
- **Fix** (Task 35) Added motivation / alignment / values / "why our firm" patterns to the prefilter. Factual exclusions such as salary, notice period, and years of experience still win. Added the applicant's relevant stored answers as a third grounded source. For in-scope free-text motivation / fit questions only, added a best-answer fallback with light safety validation (company named, no unsupported numbers, no placeholders, length cap) before the human banner.
- **Status** 🟢 Fixed
- **Evidence** `src/tools/job_context_answers/filters.py`, `stored_answers_source.py`, `best_answer.py`, `chooser.py`, `src/tools/linkedin_validation/required_answers.py`; `tests/unit/test_task35_best_answer.py`, `tests/integration/test_task35_best_answer_live.py`, `scripts/verify_task35_linkedin.py`. Live LinkedIn run on 2026-12-01 ("Senior AI Engineer" at iterate) filled the injected question in both ordinary and forced-grounded-miss modes, with zero banners and no submission. Commit: uncommitted.

## T12-004 — Job-context answers were silently off when only per-task models were set

- **Symptom** With a `.env` that sets `AUTOJOB_ANSWERS_LLM_MODEL` / `AUTOJOB_RESUME_LLM_MODEL` but no `AUTOJOB_LLM_MODEL`, every job-specific question ("why this company", "what motivated you") went to the human. The startup log showed `general=(not configured)`.
- **Root cause** `build_context_answer_chooser` required the general model (`settings.llm.configured`). With it unset, `build_fill_chooser` fell back to the store-only chooser, so the Task 12 job-context path never ran. `AnswerAttempts` also skipped the job-context second look for the same reason.
- **Fix** Added `job_context_llm_settings()` in `src/llm_model_routing.py`: the general model when set, else the answers model. The job-context chooser uses it, the second-look gate relies on the chooser type, and the startup `models` line now prints `task12/35=<model>`. With no model at all, the path stays off as before.
- **Status** 🟢 Fixed
- **Evidence** `src/llm_model_routing.py`, `src/tools/job_context_answers/chooser.py`, `src/tools/linkedin_validation/required_answers.py`, `src/main.py`; `tests/unit/test_task35_best_answer.py::test_job_context_falls_back_to_the_answers_model_when_general_is_unset`. Real `.env` check: grounded and best answers were produced with the answers model for the KordaMentha question. Commit: uncommitted.
