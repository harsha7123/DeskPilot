"""Instant commands: matched locally, run without a model call."""
import pytest

from deskpilot import history, instant

MATCHES = {
    "scroll down": ("scroll", ("down", 5)),
    "Scroll up a bit": ("scroll", ("up", 2)),
    "scroll down 10": ("scroll", ("down", 10)),
    "next tab": ("key", "ctrl+tab"),
    "zoom in": ("key", "ctrl+="),
    "press ctrl+shift+t": ("key", "ctrl+shift+t"),
    "please go back": ("key", "alt+Left"),
    'type "see you at 5, ok"': ("type", "see you at 5, ok"),
    "type hello": ("type", "hello"),
    "open notepad": ("open", "notepad"),
    "open the downloads folder": ("open", "downloads"),
    "again": ("again", False),
    "a little more": ("again", True),
    "double click": ("click", ("left", 2)),
}
TO_CLAUDE = [
    "open notepad and write a letter to Sam",
    "type a letter to my landlord",
    "find cheap flights to Rome",
    "scroll down until you see the invoice",
    "save this as report.docx on the desktop",
]


@pytest.mark.parametrize("said,want", MATCHES.items())
def test_matches(said, want):
    got = instant.match(said)
    assert got and (got.kind, got.arg) == want


@pytest.mark.parametrize("said", TO_CLAUDE)
def test_real_tasks_go_to_claude(said):
    assert instant.match(said) is None


def test_runs_without_the_model(make_agent):
    ag, api, ui = make_agent([])
    ag.instant.run = lambda ins: f"Pressed {ins.arg}."
    ag.start("next tab")
    assert not api.requests and not ag.busy
    e = history.recent(1)[0]
    assert e["instant"] is True and e["result"] == "Pressed ctrl+tab."


def test_not_performed_in_dry_run(make_agent):
    ag, api, ui = make_agent([])
    ran = []
    ag.instant.run = lambda ins: ran.append(ins)
    ag.mode = "Dry-run"
    ag.start("scroll down")
    assert not ran and not api.requests
    assert any("not performed" in str(c) for c in ui.calls)
