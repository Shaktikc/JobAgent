"""A stuck step gets a mouse then a DOM Next click, then a diagnosis (BUG-132)."""

from __future__ import annotations

import json

from src.configuration import SessionSettings, Settings
from src.state import Task4Outcome
from src.tools.linkedin_form_click import click_form_button
from src.tools.linkedin_validation import navigation
from src.tools.linkedin_validation.next_click import diagnose_next


class _Next:
    def __init__(self, diagnosis: dict | None = None, *, on_top=True, prompt=False):
        self.calls: list[str] = []
        self.diagnosis = diagnosis or {}
        self.on_top = on_top
        self.prompt = prompt

    async def evaluate(self, script, *_args):
        if script.strip() == "() => this.click()":
            self.calls.append("dom")
        elif "closedPrompt" in script:
            closed, self.prompt = self.prompt, False
            if closed:
                self.calls.append("dismiss-save-prompt")
            return json.dumps({"closedPrompt": closed, "onTop": self.on_top})
        elif "elementFromPoint" in script:
            return json.dumps(self.diagnosis)
        return None

    async def click(self):
        self.calls.append("mouse")


async def test_diagnosis_names_the_covering_element():
    why = await diagnose_next(
        _Next({"inViewport": True, "covered": True, "coveredBy": 'div.toast "Saved"'})
    )
    assert why == 'the Next button is covered by div.toast "Saved"'


async def test_diagnosis_lists_step_errors_and_disabled_state():
    why = await diagnose_next(
        _Next({"inViewport": True, "disabled": True, "errors": ["Please select a resume"]})
    )
    assert "disabled" in why and "Please select a resume" in why


async def test_stuck_step_retries_mouse_then_dom_and_reports(tmp_path, monkeypatch):
    element = _Next({"inViewport": True, "covered": True, "coveredBy": "div.overlay"})
    messages: list[str] = []

    async def read(_page):
        return True, "", [], "2/9 pages"

    async def buttons(_page):
        return [{"marker": "b0", "text": "Next", "disabled": False}]

    async def marker_element(*_args):
        return element

    async def no_rejections(*_args):
        return []

    async def blur(_page):
        return None

    monkeypatch.setattr(navigation, "_marker_element", marker_element)
    monkeypatch.setattr(navigation, "read_rejections", no_rejections)
    settings = Settings(
        data_dir=tmp_path / "data",
        session=SessionSettings(easy_apply_timeout_seconds=0.01, post_click_wait_seconds=0),
    )
    previous = "\n2/9 pages"

    result = await navigation.finish_advance(
        object(),
        await read(None),
        previous,
        settings,
        messages.append,
        Task4Outcome(),
        None,
        {},
        read=read,
        buttons=buttons,
        signature_of=lambda title, fields, step: f"{title}\n{step}",
        blur=blur,
    )

    assert result[3] == "2/9 pages"
    assert element.calls == ["mouse", "dom"]
    assert any("covered by div.overlay" in m for m in messages), messages


async def test_clipped_button_is_clicked_through_the_dom():
    element = _Next(on_top=False)
    assert await click_form_button(element) == "dom"
    assert element.calls == ["dom"], "a mouse click would land on the dialog and close it"


async def test_visible_button_gets_a_real_mouse_click():
    element = _Next(on_top=True)
    assert await click_form_button(element) == "mouse"
    assert element.calls == ["mouse"]


async def test_save_application_prompt_is_dismissed_before_clicking():
    element = _Next(on_top=True, prompt=True)
    assert await click_form_button(element) == "mouse"
    assert element.calls == ["dismiss-save-prompt", "mouse"]
