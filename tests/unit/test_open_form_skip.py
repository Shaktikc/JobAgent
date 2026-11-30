"""A job whose Easy Apply form will not open is skipped, not run-ending."""

from __future__ import annotations

import asyncio

from src.graph import _route_after_open_form
from src.nodes import open_form_skip
from src.nodes.open_form_skip import skip_failed_open_form
from src.state import ApplyState, JobDescription, Task2Outcome

_JOB_URL = "https://www.linkedin.com/jobs/view/4123456789/"


def _failing_node(error: str, *, run_id: str | None = "run-1"):
    async def node(_state):
        result = {"status": "failed", "errors": [error], "log": ["open_form: failed"]}
        if run_id:
            result["browser_run_id"] = run_id
        return result

    return node


def _state(**extra) -> ApplyState:
    task2 = Task2Outcome(job_title="Data Engineer", job_selected=True, page_url=_JOB_URL)
    return ApplyState(dry_run=False, browser_run_id="run-1", task2=task2, **extra)


def test_form_not_opening_skips_to_next_job(monkeypatch) -> None:
    monkeypatch.setattr(open_form_skip, "_session_alive", lambda run_id: True)
    node = skip_failed_open_form(
        _failing_node("open_form: Easy Apply form did not open after the click")
    )

    result = asyncio.run(node(_state()))

    assert "errors" not in result
    assert result["status"] == "skipped"
    assert result["skipped_job_ids"] == ["4123456789"]
    assert "continuing the loop" in result["log"][-1]
    assert _route_after_open_form(result) == "next_job"


def test_skip_falls_back_to_title_without_job_id(monkeypatch) -> None:
    monkeypatch.setattr(open_form_skip, "_session_alive", lambda run_id: True)
    node = skip_failed_open_form(_failing_node("open_form: no Easy Apply button"))
    state = ApplyState(
        dry_run=False,
        browser_run_id="run-1",
        task2=Task2Outcome(job_title="Data Engineer", job_selected=True),
        job_description=JobDescription(title="Data Engineer"),
    )

    result = asyncio.run(node(state))

    assert result["status"] == "skipped"
    assert result["skipped_titles"]


def test_session_failures_still_stop_the_run(monkeypatch) -> None:
    monkeypatch.setattr(open_form_skip, "_session_alive", lambda run_id: True)
    node = skip_failed_open_form(_failing_node("open_form: no open browser session"))

    result = asyncio.run(node(_state()))

    assert result["errors"]
    assert _route_after_open_form(result) == "cleanup"


def test_dead_browser_still_stops_the_run(monkeypatch) -> None:
    monkeypatch.setattr(open_form_skip, "_session_alive", lambda run_id: False)
    node = skip_failed_open_form(
        _failing_node("open_form: Easy Apply form did not open after the click")
    )

    result = asyncio.run(node(_state()))

    assert _route_after_open_form(result) == "cleanup"


def test_success_passes_through_unchanged() -> None:
    async def ok(_state):
        return {"status": "form_open", "log": ["open_form: opened"]}

    result = asyncio.run(skip_failed_open_form(ok)(_state()))

    assert result == {"status": "form_open", "log": ["open_form: opened"]}
