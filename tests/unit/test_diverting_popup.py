"""Task 34: diverting pop-ups are dismissed and the same job keeps being applied to."""

from __future__ import annotations

import json

from src.configuration import SessionSettings, Settings
from src.graph import _route_after_open_form
from src.state import Task2Outcome
from src.tools import linkedin_diverting_popup as popup
from src.tools import linkedin_easy_apply_open as opener
from src.tools.linkedin_diverting_popup import choose_popup_action
from src.tools.linkedin_easy_apply_open import open_easy_apply_form

_POPUP_MARK = "save this application"  # unique to the Task 34 pop-up query
_MODAL_JS = "jobs-easy-apply-modal"

# The dialog from the user's 2026-11-27 screenshot.
_BEST_FIT = [
    {"index": 0, "label": "Dismiss", "aria": "Dismiss", "link": False, "dismiss": True},
    {"index": 1, "label": "Senior Python Developer", "aria": "", "link": True, "dismiss": False},
    {"index": 2, "label": "update your profile", "aria": "", "link": True, "dismiss": False},
    {"index": 3, "label": "Explore more jobs", "aria": "", "link": False, "dismiss": False},
    {"index": 4, "label": "Continue applying", "aria": "", "link": False, "dismiss": False},
]


def test_continue_is_preferred_over_close() -> None:
    action, control = choose_popup_action(_BEST_FIT)
    assert action == "continue"
    assert control["label"] == "Continue applying"


def test_close_is_used_without_a_continue_button() -> None:
    action, control = choose_popup_action(_BEST_FIT[:4])
    assert action == "close"
    assert control["label"] == "Dismiss"


def test_never_explore_or_links() -> None:
    controls = [
        {"index": 0, "label": "Explore more jobs", "aria": "", "link": False},
        {"index": 1, "label": "Continue applying", "aria": "", "link": True},
        {"index": 2, "label": "View similar jobs", "aria": "", "link": False},
    ]
    assert choose_popup_action(controls) == ("escape", None)


def test_continue_to_company_site_is_not_continue() -> None:
    controls = [{"index": 0, "label": "Continue to company website", "aria": "", "link": False}]
    assert choose_popup_action(controls) == ("escape", None)


def test_icon_close_matched_by_aria_label() -> None:
    controls = [{"index": 0, "label": "", "aria": "Close", "link": False}]
    assert choose_popup_action(controls)[0] == "close"


class _Button:
    def __init__(self, page) -> None:
        self.page = page
        self.clicks = 0

    async def get_attribute(self, name: str):
        return "Easy Apply to this job" if name == "aria-label" else None

    async def evaluate(self, js: str, *args) -> str:
        return "BUTTON" if "tagName" in js else "Easy Apply to this job"

    async def click(self) -> None:
        self.clicks += 1
        self.page.on_easy_apply()


class _Page:
    """Easy Apply shows the pop-up ``popups`` times; ``Continue`` may open the form."""

    def __init__(self, *, popups: int = 1, controls=None, continue_opens: bool = True) -> None:
        self.popups_left = popups
        self.controls = controls if controls is not None else _BEST_FIT
        self.continue_opens = continue_opens
        self.popup_open = False
        self.form_open = False
        self.clicked: list[str] = []
        self.escapes = 0
        self.button = _Button(self)

    def on_easy_apply(self) -> None:
        if self.popups_left:
            self.popups_left -= 1
            self.popup_open = True
        else:
            self.form_open = True

    async def evaluate(self, js: str, *args):
        if _POPUP_MARK in js:
            if not self.popup_open:
                return json.dumps({"found": False})
            if args and args[0] == "read":
                return json.dumps(
                    {
                        "found": True,
                        "heading": "This job may not be the best fit",
                        "controls": self.controls,
                    }
                )
            label = self.controls[int(args[0])]["label"]
            self.clicked.append(label)
            self.popup_open = False
            if label == "Continue applying" and self.continue_opens:
                self.form_open = True
            return json.dumps({"found": True, "clicked": True})
        if _MODAL_JS in js:
            return json.dumps(
                {"open": self.form_open, "text": "Apply to Acme" if self.form_open else ""}
            )
        return ""

    async def press(self, key: str) -> None:
        if key == "Escape":
            self.escapes += 1
            self.popup_open = False

    async def get_elements_by_css_selector(self, selector: str) -> list:
        if self.form_open:
            return []
        return [self.button] if selector == "button.jobs-apply-button" else []

    async def get_url(self) -> str:
        return "https://www.linkedin.com/jobs/search-results/"

    async def get_title(self) -> str:
        return "Jobs"


def _settings(tmp_path) -> Settings:
    return Settings(
        session=SessionSettings(
            headless=True,
            post_click_wait_seconds=0.0,
            easy_apply_timeout_seconds=0.05,
            pane_switch_timeout_seconds=0.05,
        ),
        data_dir=tmp_path / "data",
    )


def _fast(monkeypatch) -> None:
    monkeypatch.setattr(popup, "_SETTLE_SECONDS", 0.0)
    monkeypatch.setattr(opener, "_AFTER_POPUP_SECONDS", 0.05)


async def test_continue_applying_opens_the_form_for_the_same_job(tmp_path, monkeypatch) -> None:
    _fast(monkeypatch)
    page = _Page()
    messages: list[str] = []
    outcome = Task2Outcome(job_title="AI Engineer", job_selected=True)

    opened, outcome = await open_easy_apply_form(
        page, _settings(tmp_path), messages.append, outcome
    )

    assert opened is True
    assert page.clicked == ["Continue applying"]
    assert page.button.clicks == 1
    assert outcome.diverting_popups == ["'This job may not be the best fit' -> 'Continue applying'"]
    assert outcome.diverting_popup_skipped is False
    assert any("dismissed pop-up" in m for m in messages)


async def test_closed_popup_reclicks_easy_apply(tmp_path, monkeypatch) -> None:
    _fast(monkeypatch)
    page = _Page(controls=_BEST_FIT[:4])  # no Continue button: close via Dismiss

    opened, outcome = await open_easy_apply_form(
        page, _settings(tmp_path), None, Task2Outcome(job_selected=True)
    )

    assert opened is True
    assert page.clicked == ["Dismiss"]
    assert page.button.clicks == 2
    assert "Explore more jobs" not in page.clicked


async def test_repeating_popup_skips_the_job_gracefully(tmp_path, monkeypatch) -> None:
    _fast(monkeypatch)
    page = _Page(popups=99, controls=_BEST_FIT[:4])

    opened, outcome = await open_easy_apply_form(
        page, _settings(tmp_path), None, Task2Outcome(job_selected=True)
    )

    assert opened is False
    assert outcome.diverting_popup_skipped is True
    assert len(outcome.diverting_popups) == popup.MAX_POPUP_DISMISSALS
    assert "pop-up kept blocking" in outcome.notes


async def test_no_popup_leaves_the_page_alone(monkeypatch) -> None:
    _fast(monkeypatch)
    page = _Page(popups=0)
    assert await popup.dismiss_diverting_popup(page) is None
    assert page.clicked == [] and page.escapes == 0


async def test_escape_fallback_without_a_safe_button(monkeypatch) -> None:
    _fast(monkeypatch)
    page = _Page(controls=[_BEST_FIT[3]])
    page.popup_open = True
    record = await popup.dismiss_diverting_popup(page)
    assert record["button"] == "Escape" and record["closed"] is True
    assert page.clicked == [] and page.escapes == 1


def test_route_skips_to_next_job() -> None:
    assert _route_after_open_form({"status": "skipped"}) == "next_job"


async def test_walk_guard_dismisses_popup_over_open_form(tmp_path, monkeypatch) -> None:
    from src.tools.linkedin_easy_apply_fill.form_walk.popups import PopupGuard

    _fast(monkeypatch)
    page = _Page()
    page.form_open = True
    guard = PopupGuard(page, _settings(tmp_path), lambda _m: None)

    assert await guard.clear() is None  # nothing showing
    page.popup_open = True
    assert await guard.clear() is None
    assert page.clicked == ["Continue applying"]
    assert len(guard.dismissed) == 1


async def test_walk_guard_reopens_easy_apply_when_form_closed(tmp_path, monkeypatch) -> None:
    from src.tools.linkedin_easy_apply_fill.form_walk.popups import PopupGuard

    _fast(monkeypatch)
    page = _Page(popups=0, controls=_BEST_FIT[:4])
    page.popup_open = True  # covering a closed form: Dismiss, then reopen
    guard = PopupGuard(page, _settings(tmp_path), lambda _m: None)

    assert await guard.clear() is None
    assert page.button.clicks == 1 and page.form_open is True


async def test_walk_guard_stops_on_a_repeating_popup(tmp_path, monkeypatch) -> None:
    from src.tools.linkedin_easy_apply_fill.form_walk.popups import PopupGuard

    _fast(monkeypatch)
    page = _Page()
    page.form_open = True
    guard = PopupGuard(page, _settings(tmp_path), lambda _m: None)
    note = None
    for _ in range(popup.MAX_POPUP_DISMISSALS + 1):
        page.popup_open = True
        note = await guard.clear()
    assert note and "kept covering" in note
