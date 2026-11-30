"""Keep the Task 8 loop running when one job's Easy Apply form will not open.

``open_form`` reports a job-specific failure (no Easy Apply button, the click
failed, or the form did not open after the click) as an error. Before this
wrapper that error routed the graph to ``cleanup`` and ended the whole run, so a
single stubborn job stopped an otherwise endless apply loop.

:func:`skip_failed_open_form` wraps the (self-heal guarded) ``open_form`` node:
after the guard has had its chance to recover, a job-specific failure on a still
live browser session is converted into a clean skip -- the job is excluded (by
LinkedIn job ID, else by title) and the graph goes on to ``next_job``. A failure
that is not about the job (no session, the session is gone, nothing selected)
still stops the run, because the next job could not be opened either.
"""

from __future__ import annotations

from src.nodes.self_heal_guard.helpers import NodeFn
from src.state import ApplyState

# ``open_form`` errors that mean the run itself is broken, not just this job.
_SESSION_FAILURES = (
    "no open browser session",
    "browser session is no longer available",
    "no selected job to apply to",
)


def _session_alive(run_id: str | None) -> bool:
    if not run_id:
        return False
    from src.tools.browser import get_run  # lazy: needs the browser extra

    return get_run(run_id) is not None


def _exclusion(state: ApplyState, result: ApplyState) -> ApplyState:
    """Exclude the failed job from later scans, by job ID when one is known."""
    from src.tools.linkedin_resume_gate import normalize_title  # lazy
    from src.tools.linkedin_validation.identity import job_id_from_url  # lazy

    task2 = result.get("task2") or state.get("task2")
    description = state.get("job_description")
    urls = [task2.page_url if task2 else "", description.page_url if description else ""]
    identity = next(filter(None, map(job_id_from_url, urls)), "")
    if identity and identity not in (state.get("skipped_job_ids") or []):
        return {"skipped_job_ids": [identity]}
    title = (task2.job_title if task2 else "") or (description.title if description else "")
    if title.strip():
        return {"skipped_titles": [normalize_title(title)]}
    return {}


def skip_failed_open_form(node_fn: NodeFn) -> NodeFn:
    """Turn a job-specific ``open_form`` failure into a skip to the next job."""

    async def guarded(state: ApplyState) -> ApplyState:
        result = await node_fn(state)
        errors = result.get("errors") or []
        if state.get("dry_run", True) or not errors:
            return result
        reason = str(errors[0])
        if any(marker in reason for marker in _SESSION_FAILURES):
            return result
        run_id = result.get("browser_run_id") or state.get("browser_run_id")
        if not _session_alive(run_id):
            return result

        update: ApplyState = {
            key: value for key, value in result.items() if key not in ("errors", "status")
        }
        update.update(_exclusion(state, result))
        update["status"] = "skipped"
        update["log"] = list(result.get("log") or []) + [
            f"open_form: skipping this job and continuing the loop ({reason})"
        ]
        return update

    guarded.__name__ = getattr(node_fn, "__name__", "open_form")
    guarded.__doc__ = getattr(node_fn, "__doc__", None)
    return guarded


__all__ = ["skip_failed_open_form"]
