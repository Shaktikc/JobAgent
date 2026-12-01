"""The form walk always looks for Submit and hands off to auto-submit (BUG-131).

A 7-page LinkedIn form exhausted the walk's 10-iteration safety cap exactly as
its last click landed on the Submit page, so the job failed with "form did not
reach the final step" instead of being submitted.
"""

from __future__ import annotations

import pytest

from src.configuration import SessionSettings, Settings
from src.tools.linkedin_easy_apply_fill.form_walk import core, submit_step


class _Form:
    """A fake multi-page form: each Next click moves one page on."""

    def __init__(self, pages: list[list[dict]]):
        self.pages = pages
        self.index = 0
        self.clicks = 0

    @property
    def buttons(self) -> list[dict]:
        return self.pages[self.index]


class _Element:
    def __init__(self, form: _Form):
        self.form = form

    async def click(self):
        self.form.clicks += 1
        self.form.index = min(self.form.index + 1, len(self.form.pages) - 1)


class _NoPopups:
    dismissed = 0

    def __init__(self, *_):
        pass

    async def clear(self):
        return ""


def _settings(tmp_path) -> Settings:
    return Settings(
        data_dir=tmp_path / "data",
        session=SessionSettings(
            ask_human=False, post_click_wait_seconds=0, easy_apply_timeout_seconds=0.05
        ),
    )


NEXT = {"marker": "b0", "text": "Next", "disabled": False}
REVIEW = {"marker": "b0", "text": "Review", "disabled": False}
SUBMIT = {"marker": "b1", "text": "Submit application", "disabled": False}


@pytest.fixture
def walk(monkeypatch):
    def install(form: _Form):
        async def read_form(_page):
            return True, "", [], f"page {form.index}"

        async def read_buttons(_page):
            return list(form.buttons)

        async def step_when_ready(_page, _settings, opened, title, fields, step):
            return opened, title, fields, step, True, list(form.buttons)

        async def finish_advance(page, *_args, **_kwargs):
            return await read_form(page)

        async def fill_step(*_args, **_kwargs):
            return 0, 0, [], []

        async def no_rejections(*_args):
            return []

        async def marker_element(_page, _attr, _marker):
            return _Element(form)

        async def no_pace(_settings):
            return None

        monkeypatch.setattr(core, "PopupGuard", _NoPopups)
        monkeypatch.setattr(core, "read_form", read_form)
        monkeypatch.setattr(core, "read_form_buttons", read_buttons)
        monkeypatch.setattr(submit_step, "read_form_buttons", read_buttons)
        monkeypatch.setattr(core, "_step_when_ready", step_when_ready)
        monkeypatch.setattr(core, "finish_advance", finish_advance)
        monkeypatch.setattr(core, "_fill_step", fill_step)
        monkeypatch.setattr(core, "read_rejections", no_rejections)
        monkeypatch.setattr(core, "_marker_element", marker_element)
        monkeypatch.setattr(core, "_pace", no_pace)

    return install


class _UrlPage:
    async def get_url(self):
        return "https://www.linkedin.com/jobs/view/1/"

    async def evaluate(self, *_args):
        return None


async def _run(tmp_path):
    return await core._task4_on_page(
        _UrlPage(), None, None, {}, _settings(tmp_path), lambda _m: None, chooser=object()
    )


async def test_cap_reached_on_the_submit_page_is_the_terminal_step(tmp_path, walk, monkeypatch):
    monkeypatch.setattr(core, "_MAX_FORM_STEPS", 2)
    form = _Form([[NEXT], [REVIEW], [SUBMIT]])
    walk(form)

    outcome = await _run(tmp_path)

    assert form.index == 2, "the last click landed on the Submit page"
    assert outcome.reached_terminal_step is True
    assert "did not reach the final step" not in outcome.notes
    assert form.clicks == 2, "the walk never clicks Submit itself"


async def test_cap_reached_without_submit_still_reports_the_stop(tmp_path, walk, monkeypatch):
    monkeypatch.setattr(core, "_MAX_FORM_STEPS", 2)
    walk(_Form([[NEXT], [NEXT], [NEXT], [SUBMIT]]))

    outcome = await _run(tmp_path)

    assert outcome.reached_terminal_step is False
    assert "did not reach the final step within 2 steps" in outcome.notes


async def test_enabled_submit_is_preferred_over_a_next_like_button(tmp_path, walk):
    form = _Form([[REVIEW, SUBMIT], [NEXT]])
    walk(form)

    outcome = await _run(tmp_path)

    assert outcome.reached_terminal_step is True
    assert form.clicks == 0, "a step with an enabled Submit is terminal"


def test_disabled_submit_is_not_terminal():
    assert submit_step.enabled_submit_button([{**SUBMIT, "disabled": True}, NEXT]) is None
    assert submit_step.enabled_submit_button([NEXT, SUBMIT]) == SUBMIT


async def test_submit_step_reached_waits_for_a_late_footer(monkeypatch):
    reads = iter([[], [NEXT], [SUBMIT]])

    async def read_buttons(_page):
        return next(reads, [SUBMIT])

    monkeypatch.setattr(submit_step, "read_form_buttons", read_buttons)
    monkeypatch.setattr(submit_step.asyncio, "sleep", _instant)

    assert await submit_step.submit_step_reached(object(), timeout=5) is True


async def _instant(_seconds):
    return None
