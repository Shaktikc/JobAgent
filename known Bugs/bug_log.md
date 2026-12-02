# Bug Log — master index

A single place that tracks every bug found in AutoJobApply and how it was fixed.
Bugs are split into one file per Task category, with a `general_bugs.md` file for
bugs that cannot be attributed to a single task.

Each entry records the **symptom** (what was observed), the **root cause**, the
**fix**, and the **evidence** (source, tests, and the commit(s)). Bug IDs are
stable — link to `BUG-NNN` from commits, PRs, or task notes.

- Status markers (at a glance):
  - 🟢 **Fixed** — the bug is fixed and guarded by a test/evidence.
  - 🟡 **Fixed (superseded)** — fixed once, but a later change replaced the first
    fix (check the current code, not just the entry).
  - 🔴 **Open** — known, not fixed yet.
  - ⚪ **Won't fix** — intentionally not fixed.
- New bugs go in the file for their task; if no single task owns the root cause,
  put it in [`general_bugs.md`](general_bugs.md).
- Keep newest entries at the bottom of each file so it reads chronologically.

## Files

| File | Scope |
|------|-------|
| [task_28_bugs.md](task_28_bugs.md) | Task 28: latest runtime log and visible-window sizing; BUG-125, BUG-126 🟢 Fixed |
| [`task_18_bugs.md`](task_18_bugs.md) | Startup query live verification (TASK18-001) |
| [`task_26_bugs.md`](task_26_bugs.md) | Completed human answers, inactivity, Done and persistence |
| [`task_25_bugs.md`](task_25_bugs.md) | Truthful answer type conversion, numeric text controls and exact constraints |
| [`task_24_bugs.md`](task_24_bugs.md) | Required-question detection and bounded answer recovery |
| [`task_1_bugs.md`](task_1_bugs.md) | Login, job search, "Try AI job search", Easy Apply filter |
| [`task_2_bugs.md`](task_2_bugs.md) | Select a job, find/click the Easy Apply button |
| [`task_3_bugs.md`](task_3_bugs.md) | Read the job description, pick the best resume |
| [`task_4_bugs.md`](task_4_bugs.md) | Fill the Easy Apply form, attach the resume, advance steps |
| [`task_5_bugs.md`](task_5_bugs.md) | Ask the human for unknown answers, remember them |
| [`task_6_bugs.md`](task_6_bugs.md) | Skip jobs already marked "Applied" |
| [`task_13_bugs.md`](task_13_bugs.md) | Date posted → "Past 24 hours" filter |
| [`task_16_bugs.md`](task_16_bugs.md) | Strict resume matching, skipping unmatched jobs, closing a skipped form |
| [`task_20_bugs.md`](task_20_bugs.md) | Historical validation-skip bugs; Task 20 code removed by user request |
| [`task_21_bugs.md`](task_21_bugs.md) | Visible question labels, universal no-asterisk filtering and optional-field preservation |
| [`task_22_bugs.md`](task_22_bugs.md) | Automatic submission preflight and manual-mode compatibility |
| [`task_23_bugs.md`](task_23_bugs.md) | Independent task models and required-label issues exposed by live verification |
| [`self_healing_skill_bugs.md`](self_healing_skill_bugs.md) | Repair skill location and attachment |
| [`self_healing_bugs.md`](self_healing_bugs.md) | Self-healing loop: auto-captured Easy Apply crashes, recovery, same-job resume |
| [`task_36_bugs.md`](task_36_bugs.md) | Salary-range choice questions answered from the stored salary + $10k |
| [`general_bugs.md`](general_bugs.md) | Browser session, profile/CDP, CLI, cleanup, build, security, tests |

> Task 7 (pagination) and Task 8 (await submit / next job) have no distinct root
> bugs of their own: their defects live in Task 2's list handling (BUG-019) and
> in the shared cleanup/session code (BUG-030).

## Quick index

| ID | Task / area | Symptom (short) | Status | Fix commit(s) |
|----|-------------|-----------------|--------|---------------|
| BUG-001 | General — browser session | browser-use killed the browser between pipeline tasks | 🟢 Fixed | `a175262` |
| BUG-002 | Task 4 — read | unreadable form silently looked empty → every field `NEEDS_REVIEW` | 🟢 Fixed | `24d381f` |
| BUG-003 | Task 4 — walk | fill only touched the first modal step (`1/4` pages) | 🟢 Fixed | `24d381f` |
| BUG-004 | Task 3 — read | `get_state_as_text` was dead after an agent run | 🟢 Fixed | `24d381f` |
| BUG-005 | Task 4 — evidence | no screenshot on a failed application | 🟢 Fixed | `14719e9` |
| BUG-006 | Task 5 — verify | unrecognized required fields dropped from review | 🟢 Fixed | `14719e9` |
| BUG-007 | General — tests | `Page.evaluate` needed the arrow-function form | 🟢 Fixed | `24ccc4a` |
| BUG-008 | General — tests | "applied today" test hard-coded a date | 🟢 Fixed | `2cd64a6` |
| BUG-009 | General — build | `poetry.lock` out of sync for a clean install | 🟢 Fixed | `43e55f1` |
| BUG-010 | General — security | candidate PII resumes committed to git | 🟢 Fixed | `4111f4d` |
| BUG-011 | Task 1 — search | "Try AI job search" button not clicked (markup/label) | 🟢 Fixed | `1dbb380`, `2dd5005`, `e5a7c7d` |
| BUG-012 | Task 1 — search | click navigated/reloaded, `Element.click()` looked failed | 🟢 Fixed | `4eee839`, `1dbb380` |
| BUG-013 | Task 1 — search | "many buttons clicked at once" on a half-loaded page | 🟢 Fixed | `48b4eb6` |
| BUG-014 | Task 1 — search | AI detour left zero job cards (semantic mode) | 🟡 Fixed (superseded) | `888e11d` → `9270f3a` |
| BUG-015 | Task 1 — search | "no page reload" rule was wrong | 🟡 Fixed (superseded) | `9270f3a` |
| BUG-016 | Task 1 — filter | Easy Apply **filter** confused with the blue apply button | 🟢 Fixed | (Task 1 filter fix) |
| BUG-017 | Task 2 — cards | AI/semantic job cards were `div[role=button]`, not found | 🟢 Fixed | `6d369f7` |
| BUG-018 | Task 2 — apply | fallback scan picked a job **card** as the apply button | 🟢 Fixed | `9ad31a9` |
| BUG-019 | Task 2/8 — list | stale card handles after a click → jobs silently skipped | 🟢 Fixed | `84b0bb5` |
| BUG-020 | Task 6 — skip | whole-page-Applied page stopped with no clear reason | 🟢 Fixed | `d9d571e` |
| BUG-021 | Task 3 — read | description read *after* Easy Apply → empty → LLM "none" | 🟢 Fixed | `7dce47d` |
| BUG-022 | Task 4 — form | inline hashed-class Easy Apply form not found | 🟢 Fixed | `84b0bb5` |
| BUG-023 | Task 4 — form | first matching modal was a hidden unrelated dialog | 🟢 Fixed | (Task 4 modal fix) |
| BUG-024 | Task 5 — ask | pre-filled controls (Email/Phone) wrongly asked about | 🟢 Fixed | `4eee839`/`99265a0` |
| BUG-025 | Task 5 — ask | empty "Use answer" silently marked the question skipped | 🟢 Fixed | `2b60465` |
| BUG-026 | Task 5 — ask | banner input vs. typing in the real form field | 🟡 Fixed (superseded) | `99265a0` |
| BUG-027 | General — profile | crashed run's stale lock → "exited before CDP became available" | 🟢 Fixed | `888e11d` |
| BUG-028 | General — profile | second launch force-killed a live browser → CDP drop (`WinError 1225`) | 🟢 Fixed | `888e11d` |
| BUG-029 | General — CLI | "I/O operation on closed pipe" noise after a successful run | 🟢 Fixed | `2b60465` |
| BUG-030 | General — cleanup | agent closed the browser on timeout (it must never close it) | 🟢 Fixed | `ef2ad44`, `31553e2` |
| BUG-031 | Task 3 — match | unread description treated as "no resume matched" | 🟢 Fixed | `7dce47d` |
| BUG-032 | Task 4 — walk | walk stopped at a field-less review step ("form did not advance") | 🟢 Fixed | (uncommitted) |
| BUG-033 | General — UI overlay | Task 9 status panel rendered behind LinkedIn's Easy Apply modal | 🟢 Fixed | (uncommitted) |
| BUG-034 | Task 4/10 — answers | "Experience on AI?" reported unknown despite the store covering it | 🟢 Fixed | (uncommitted) |
| BUG-035 | Task 4/5 — checkbox groups | a checkbox group was one question per option → the human's tick was never saved | 🟢 Fixed | (uncommitted) |
| BUG-036 | Task 2 — open the job | a job with Easy Apply was skipped as "no Easy Apply" (stale details pane) | 🟢 Fixed | `fdb6585` |
| BUG-037 | Task 5 — dropdown answers | a select prompt ("Select an option") was saved as the answer, then leaked into the next question | 🟢 Fixed | (uncommitted) |
| BUG-038 | Task 3 — match | resume match hung for minutes / failed as "unusable match reply" | 🟢 Fixed | `1ca5311` |
| BUG-039 | Task 3 — read | job title read as "0 notifications" → weak resume match | 🟢 Fixed | `1ca5311` |
| BUG-040 | Task 2 — pane | every clicked job "did not open" (search-query tab title) | 🟢 Fixed | `f928866` |
| BUG-041 | Task 8 — loop | advanced to the next job without a real submission | 🟢 Fixed | `f928866` |
| BUG-042 | Task 4 — walk | stopped at Review before the next step rendered; optional unfilled field failed the run | 🟢 Fixed | `e5a21a2` |
| BUG-043 | Self-Healing — import | state ↔ tools import cycle broke graph test collection | 🟢 Fixed | (uncommitted) |
| BUG-044 | Self-Healing — bug log | repeated fingerprint crashed on Windows backslash paths | 🟢 Fixed | (uncommitted) |
| BUG-045 | Self-Healing — bug log | index update overwrote symptom/status columns | 🟢 Fixed | (uncommitted) |
| BUG-046 | Self-Healing — reopen | same-job reopen ignored non-HTTP job URLs | 🟢 Fixed | (uncommitted) |
| BUG-047 | Self-Healing — reopen | failed reopen left the new browser holding the profile | 🟢 Fixed | (uncommitted) |
| BUG-048 | Task 4 — walk | one swallowed Next click stopped the walk as "form did not advance" | 🟢 Fixed | (uncommitted) |
| BUG-049 | Self-Healing — evidence | failure screenshot captured the active tab, not the failing page | 🟢 Fixed | (uncommitted) |
| BUG-050 | Task 11 — trigger | stuck walk with an already-listed resume never started self-healing | 🟢 Fixed | (auto-recorded) |

| BUG-051 | Self-Healing — fill | form did not advance to a new step: no resume control found on this form step; form did not advance to a new step; stopp | 🔴 Open | (pending) |

| BUG-052 | Task 4/11 — required field | SDUI required question read as optional → walk stuck as "form did not advance" | 🟢 Fixed | (uncommitted) |

| BUG-053 | Self-Healing — fill | a human-answered radio lost its marker → "required field was not filled" | 🟢 Fixed | (uncommitted) |
| BUG-054 | Task 8 — loop | post-apply "resume to profile" promo modal not closed → no next job | 🟢 Fixed | (uncommitted) |

| BUG-055 | Task 4 — fill | a human-answered radio lost its marker → "required field was not filled" | 🟢 Fixed | (uncommitted) |

| BUG-056 | Task 4 — SDUI walk | heading/page root before controls + uncommitted city typeahead → false "advance", no resume attached | 🟢 Fixed | (uncommitted) |

| BUG-057 | Task 4 — fill | an LLM-answered radio lost its marker → "required field was not filled" | 🟢 Fixed | (auto-recorded) |

| BUG-058 | Task 4 — required-only | optional (no `*`) diversity questions were asked/filled and paused the run | 🟡 Fixed (superseded) | `2d26b71`; Task 21 BUG-094/095 |
| BUG-059 | Task 4/5 — SDUI checkbox group | group question read as each option's text, and the human's ticks were never saved | 🟢 Fixed | `2d26b71` |
| BUG-060 | Task 8 — submit detection | real submission not detected (SDUI dialog + wrong card) → stuck on "waiting for you to submit" | 🟢 Fixed | (uncommitted) |
| BUG-061 | Task 8 — submit wait | closing the browser during the wait left the run hung forever | 🟢 Fixed | (uncommitted) |

| BUG-062 | Self-Healing — fill | form did not advance to a new step: no resume control found on this form step; form did not advance to a new step; stopp | 🔴 Open | (pending) |
| BUG-063 | Task 8 — pagination | stopped on page 1 when the remaining unapplied cards had no Easy Apply instead of advancing | 🟢 Fixed | (uncommitted) |
| BUG-064 | Task 11 — crash guard | a crash outside `fill` (e.g. `next_job`) ended the run and self-healing never ran | 🟢 Fixed | (uncommitted) |

| BUG-065 | Self-Healing — browse/search | returned Task 1/2 failure could not close the failed browse browser, and was mis-filed as a fill exception | 🟢 Fixed | (uncommitted) |
| BUG-066 | Task 7/8 — pagination | new hashed-class pagination controls were missed, then the run stopped without task-level self-healing | 🟢 Fixed | (uncommitted) |
| BUG-067 | Task 9/11 — input lock | human mouse/keyboard could change the page while the agent was working | 🟢 Fixed | (uncommitted) |

| BUG-068 | Self-Healing — next job/pagination | results pagination could not advance: CDP click swallowed; now falls back to a DOM click, then a direct `start=25` URL navigation | 🟢 Fixed | (uncommitted) |

| BUG-069 | Self-Healing — next job/pagination | retry still stopped on pagination; self-healing classifier/capture/buglog were not reloaded after repair | 🟡 Fixed (superseded) | (uncommitted) |
| BUG-070 | Self-Healing — repair agent | autonomous repair asked a file-split approval question, exited 1, and stopped the loop | 🟢 Fixed | (uncommitted) |
| BUG-071 | Task 13 — Date posted | a checked "Past 24 hours" radio was accepted though the results URL was not filtered | 🟢 Fixed | (uncommitted) |
| BUG-072 | Task 3 — read | AI/search job view read "Are these results helpful?" + the job list as the job | 🟢 Fixed | `55a7838` |
| BUG-073 | Task 16 — skip/close | a hidden Easy Apply modal still read as open, so a closed skip looked stuck | 🟢 Fixed | `29c0aff` |
| BUG-074 | Task 16 — skip identity | a skipped card gained " (Verified job)" and was reopened as a "new" job | 🟢 Fixed | `29c0aff` |
| BUG-075 | Self-Healing — browse/search | "job search returned no results" from an aborted verification run (empty evidence bundle) | ⚪ Won't fix | (not a product defect) |
| BUG-076 | Task 16 — skip identity | skip set used the description title, so cards with longer titles were reopened and the loop alternated | 🟢 Fixed | `121bffb` |

| BUG-077 | Self-Healing — browse/search | unexpected exception while filling the form: another browser is already using the autojobapply profile c:\users\shakt\on | 🔴 Open | (pending) |
| BUG-078 | Task 3 — match | a strong candidate was skipped when the LLM's single choice was only partial | 🟢 Fixed | (uncommitted) |
| BUG-079 | Task 3 — profile | profiles dropped leadership/platform/AI-tool evidence and were reused after prompt changes | 🟢 Fixed | (uncommitted) |

| BUG-080 | Self-Healing — match/resume | transient LLM connection error aborted the resume match | 🟢 Fixed | (uncommitted) |
| BUG-081 | Self-Healing — match/resume | match-stage capture reused the previous job's Task 4 fields/notes | 🟢 Fixed | (uncommitted) |
| BUG-082 | Task 4/5 — SDUI radio options | a radio's aria-label (the question) was read as the option and saved as the answer | 🟢 Fixed | (uncommitted) |
| BUG-083 | Task 5/9 — input lock | a watch tick or command tail re-locked the page during a human turn, so the human could not answer | 🟢 Fixed | (uncommitted) |

| BUG-084 | Self-Healing — browse/search | unexpected exception while filling the form: another browser is already using the autojobapply profile c:\users\shakt\on | 🔴 Open | (pending) |

| BUG-085 | Self-Healing — fill | form did not advance to a new step: no resume control found on this form step; form did not advance to a new step; stopp | 🔴 Open | (pending) |

| BUG-089 | Task 16 — strict gate | top-level fit overrides candidate ratings, admitting weak resumes or skipping strong ones | 🔴 Open | (pending) |
| BUG-086 | Task 16 — malformed match | JSON without a match decision is silently treated as no-match | 🔴 Open | (pending) |
| BUG-087 | Task 16 — legacy fallback | a partial selection bypasses remembered-resume and upload fallbacks | 🔴 Open | (pending) |
| BUG-088 | Task 16/17 — spec sync | Task 16 retained the old 100-skip default after Task 17 changed it to 0 | 🟢 Fixed | (uncommitted documentation sync) |

| BUG-090 | Self-Healing — fill | form did not advance to a new step: no resume control found on this form step; form did not advance to a new step; stopp | 🔴 Open | (pending) |
| BUG-091 | Task 20 — validation | rejected inputs were retried or treated as fill failures instead of durable skips | 🟡 Fixed (superseded) | Task 20 removed by user request; base `d732dc4` |
| BUG-092 | Task 20 — posting identity | semantic cards reopened a rejected job because its ID lives in `componentkey` | 🟡 Fixed (superseded) | Task 20 removed by user request; base `d732dc4` |
| BUG-093 | Task 20 — feedback | informational field feedback could be mistaken for rejection | 🟡 Fixed (superseded) | Task 20 removed by user request; base `d732dc4` |
| BUG-094 | Task 21 — optional questions | metadata marked unstarred questions required, causing answering/prompts/storage | 🟢 Fixed | uncommitted; base `d732dc4` |
| BUG-095 | Task 21 — question labels | visible group markers were lost or borrowed from other questions/options | 🟢 Fixed | uncommitted; base `d732dc4` |
| BUG-096 | Task 21 — starred text questions | nested character counters hid salary/experience/notice labels, causing required fields to be skipped | 🟢 Fixed | uncommitted; base `d732dc4` |
| BUG-097 | Task 20 removal — graph | deleting the fill skip branch also removed Task 16's match skip route | 🟢 Fixed | uncommitted; base `d732dc4` |
| BUG-098 | Task 20 — step identity | validation feedback/counters looked like a new step and caused extra navigation | 🟢 Fixed | Chromium success/rejection checks; fix commit `479be98` |
| BUG-099 | Task 20 — recovery/skip | unresolved input errors had no correction, durable JSON and continuation route | 🟢 Fixed | LinkedIn correction + logged discard + next posting; fix commit `479be98` |
| BUG-100 | Task 20 — constraints | referenced character counters did not supply maxlength | 🟢 Fixed | real LinkedIn layout + Chromium counter regression; fix commit `479be98` |
| BUG-101 | Task 20 — error semantics | explicit field errors with unfamiliar text were ignored | 🟢 Fixed | Chromium aria-errormessage regression; fix commit `479be98` |
| BUG-102 | Task 20 — late validation | validation appearing only after a navigation retry was missed | 🟢 Fixed | navigation regression; fix commit `479be98` |
| BUG-103 | Task 20 — correction failure | correction exceptions could lose validation context and trigger structural recovery | 🟢 Fixed | exception/no-healing regressions; fix commit `479be98` |
| BUG-104 | Task 20 — human flow | a rejected field prematurely aborted another question's human prompt | 🟢 Fixed | unrelated-question + human-answer regressions; fix commit `479be98` |
| BUG-105 | Task 20 — factual integrity | a grounded shorter answer could change a pre-existing fact | 🟢 Fixed | numeric/negative/new-fact guards; fix commit `479be98` |
| BUG-106 | Task 22 — checkbox groups | valid required checkbox selection blocked by unique option names | 🟢 Fixed | shared group rules + regression; uncommitted, base `128eb75` |
| BUG-107 | Task 22 — manual compatibility | manual verification summary changed during integration | 🟢 Fixed | preserve existing summary + regression; uncommitted, base `128eb75` |
| BUG-108 | Self-healing — skill lookup | repair wrapper omitted the skill after the .agents migration | 🟢 Fixed | current path with legacy fallback + regression; uncommitted, base `128eb75` |
| BUG-109 | Task 22 — confirmation | re-rendered semantic and verified-title cards missed a successful submission | 🟢 Fixed | live CORTO probe + Chromium regressions; uncommitted, base `128eb75` |
| BUG-110 | Task 22 — click geometry | offscreen Submit was clicked at coordinates calculated before scrolling | 🟢 Fixed | pre-scroll + exactly-once click regression; uncommitted, base `128eb75` |
| BUG-111 | Task 22 — failure reporting | unconfirmed automatic attempts looked completed and retained no evidence | 🟢 Fixed | needs_review + diagnostic evidence regressions; uncommitted, base `128eb75` |
| BUG-112 | Task 23/21 — generated markers | CSS asterisks were lost, so required questions never reached Task 10 | 🟢 Fixed | 14 browser regressions + real LinkedIn two-model fill; uncommitted, base `b560bb6` |
| BUG-113 | Task 22/9 — review input handoff | final review or a stopped manual wait left mouse/keyboard ignored | 🟢 Fixed | 811 tests + 17 browser checks; real LinkedIn input verified; uncommitted, base `b560bb6` |

| BUG-114 | Task 22/4 — resume click geometry | offscreen upload/listed resume controls were missed, blocking automatic submission | 🟢 Fixed | two reproduced browser failures; 13 browser checks + 811 tests; uncommitted, base `b560bb6` |
| BUG-115 | Task 24 — required answers | missing required-group feedback never reaches answer recovery | 🟢 Fixed | 832 tests; Chromium checks; exact real Bluebird recovery + safe skip; uncommitted, base `addac8f` |
| BUG-116 | Task 24/5/26 — human completion | partial text is saved or reused after Skip/timeout | 🟢 Fixed | completion/recovery regressions + Chromium typing and checkbox checks; uncommitted, base `addac8f` |
| BUG-117 | Task 24 — recovery navigation | an offscreen footer can consume the correction retry by scrolling | 🟢 Fixed | offscreen-footer browser regression + real LinkedIn recovery; uncommitted, base `addac8f` |
| BUG-118 | Task 25 — type conversion | truthful rejected answers lack a prioritised number/text repair and conversion audit | 🟢 Fixed | Task 25 regressions + real LinkedIn review; uncommitted, base `addac8f` |
| BUG-119 | Task 25 — numeric sanitisation | erased numeric input bypasses the original entered fact | 🟢 Fixed | failing then passing native-number Chromium case; uncommitted, base `addac8f` |
| BUG-120 | Task 25 — SDUI numeric text | numeric questions expose only text controls and generic invalid feedback | 🟢 Fixed | real Bluebird failure then `7 years` → `7` accepted; uncommitted, base `addac8f` |
| BUG-121 | Task 25/20 — numeric step | finite Decimal precision admits a forbidden fractional tail | 🟢 Fixed | precision regression + shared constraint tests; uncommitted, base `addac8f` |

| BUG-122 | Task 26 — completion gating | unfinished answers and premature checkbox completion | 🟢 Fixed | Unit/Chromium regressions and real LinkedIn; uncommitted, base `addac8f` |
| BUG-123 | General — classic browser fixture | required unknown City prevents the expected second step | 🔴 Open | Reproduced twice; Task 26 prompt disabled in fixture |

Task 26 follow-up: [BUG-124](task_26_bugs.md) — 🟢 Fixed — native-modal inertness redirected Done clicks to LinkedIn's backdrop. Real pointer regression and live WNS verification passed; uncommitted, base `0f63da8`.

| BUG-125 | Task 5 — consent capture | single unnamed checkbox disappears from answer tracking after re-render | 🟢 Fixed | Chromium regression and real NCS LinkedIn before/after reader check; uncommitted, base `d30dd2e` |

| BUG-127 | [Task 4](task_4_bugs.md) | Metro Finance city suggestion was counted before selection | 🟢 Fixed | Real LinkedIn page 2/3 and Chromium regression, uncommitted on 7ae0ebe |

| BUG-128 | [Task 8](task_8_bugs.md) | Missing résumé attachment ended the job scan | 🟢 Fixed | Regression and live LinkedIn next-job selection, uncommitted on 7ae0ebe |

| BUG-129 | [Task 2](task_2_bugs.md) | "Job search safety reminder" after Easy Apply stalled the run; now closed and the job skipped | 🟢 Fixed | Unit regression; live re-check pending; uncommitted on 17edbb9 |

## Template for new entries


Add the entry to the file for its task (or `general_bugs.md`), and add a row to
this index.

```markdown
### BUG-NNN — <short title>

- **Symptom:** <what was observed / how it reproduced>
- **Root cause:** <the underlying defect>
- **Fix:** <what changed>
- **Status:** 🟢 Fixed | 🟡 Fixed (superseded) | 🔴 Open | ⚪ Won't fix
- **Evidence:** <source files, tests, and commit(s)>
```

| BUG-T1-REPEAT | [Task 1](task_1_bugs.md) | AI search repeated three times | 🟢 Fixed; verified on LinkedIn | Uncommitted |

- Subtask 25.1: over-limit text recovery ? Open; see [Task 25 bugs](task_25_bugs.md).

| T30-001 / T30-002 / T30-003 | [Task 30](task_30_bugs.md) | Reporter rebinding and test assertion placement | ?🟢 Fixed | Uncommitted |

| T30-004 | [Task 30](task_30_bugs.md) | Public fallback pricing ignored by Git | 🟢 Fixed | Uncommitted |

| T12-001 | [Task 12](task_12_bugs.md) | Lost job-context rejection before the human prompt | 🟢 Fixed | Uncommitted |

| T12-002 | [Task 12](task_12_bugs.md) | Job-context miss prompted before a second read of available evidence | 🟢 Fixed | Uncommitted |

| T31-001 / T31-002 / T31-003 | [Task 31](task_31_bugs.md) | Missed stored answers, unnecessary checkbox prompts, and live verification timing | 🟢 Fixed | Uncommitted |

| T34-001 / T34-002 | [Task 34](task_34_bugs.md) | Rendering Easy Apply dialog taken for a pop-up; icon close logged as "X" | 🟢 Fixed | Uncommitted |

| BUG-130 | [Task 8](task_8_bugs.md) | Easy Apply form that would not open ended the apply loop | 🟢 Fixed | Uncommitted |

| BUG-131 | [Task 4](task_4_bugs.md) | Long form ran out of walk steps on the Submit page; run failed instead of submitting | 🔴 Open (live check pending) | Uncommitted |

| BUG-132 | [Task 4](task_4_bugs.md) | Cut-off Next click hit the dialog edge → "Save this application?" blocked the form | 🟢 Fixed | Uncommitted |

| BUG-133 | [Task 4](task_4_bugs.md) | Salary "120,000" rejected as "Invalid input" on OFX; now re-entered as "120000" | 🔴 Open (live check pending) | Uncommitted |

| T12-003 | [Task 12](task_12_bugs.md) | Motivation / values question ("What motivated you to apply to KordaMentha…") not recognised; went to the human (fixed by Task 35) | 🟢 Fixed | Uncommitted |

| T12-004 | [Task 12](task_12_bugs.md) | Job-context answers silently off when `AUTOJOB_LLM_MODEL` is unset (only per-task models in `.env`) | 🟢 Fixed | Uncommitted |

| T36-001 | [Task 36](task_36_bugs.md) | Salary-range dropdown (KordaMentha) went to the human although a salary was stored | 🟢 Fixed (live check pending) | Uncommitted |
