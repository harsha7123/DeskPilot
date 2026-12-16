"""Drive, Dry-run and Guide, and the element re-check. Input is recorded, never posted."""
import pytest

from conftest import FakeGuard, FakeUI
from deskpilot.agent import Agent


class RecordingScreen:
    mouse_speed = 0.0

    def __init__(self):
        self.did = []

    def cursor(self): return "X=1, Y=2"
    def cursor_real(self): return (1, 2)
    def to_real(self, xy): return xy
    def to_scaled(self, x, y): return (x, y)

    def __getattr__(self, name):
        if name in ("click", "drag", "scroll", "type_text", "key", "hold_key", "_move", "click_real"):
            return lambda *a, **k: self.did.append(name)
        raise AttributeError(name)


class FakeA11y:
    """Stands in for the accessibility tree. Tests set what is under the pointer, which app has focus, etc."""

    def __init__(self, changed=False, label="", process="notepad.exe", field="", password=False, ours=False,
                 own_at=False):
        self.changed, self.label, self.process, self.field = changed, label, process, field
        self.password, self.ours, self.own_at = password, ours, own_at

    def foreground(self):
        return {"process": self.process, "title": "", "ours": self.ours}

    def focused(self):
        return {"type": "EditControl", "name": self.field, "password": self.password}

    def own_window_at(self, x, y):
        return self.own_at

    def is_password(self, i):
        return self.password

    def verify(self, i):
        if self.changed:
            raise ValueError(f'element {i} changed from "Save" to "Delete"; call ui_elements again')
        return 100, 200, "Save"

    def set_text(self, i, t):
        return True

    def label_at(self, x, y):
        return self.label


@pytest.fixture
def setup():
    scr, ui = RecordingScreen(), FakeUI()
    ag = Agent(ui, FakeGuard(), scr)
    ag.speaker.enabled = False
    ag.a11y = FakeA11y()
    return ag, scr, ui


def test_dry_run_acts_on_nothing(setup):
    ag, scr, ui = setup
    ag.mode = "Dry-run"
    assert "Dry run" in ag._computer("left_click", {"coordinate": [10, 20]})
    r = ag._element_action("click_element", {"id": 3})
    assert "Dry run" in r and '"Save"' in r
    assert ag._computer("cursor_position", {}) == "X=1, Y=2", "looking is still allowed"
    assert scr.did == []
    assert "flash" in ui.names(), "it still shows where it would act"


@pytest.mark.parametrize("call", [("type", {"text": "hi"}), ("left_click", {"coordinate": [1, 1]})])
def test_guide_never_acts(setup, call):
    ag, scr, _ = setup
    ag.mode = "Guide"
    with pytest.raises(RuntimeError, match="Guide"):
        ag._computer(*call)
    with pytest.raises(RuntimeError, match="Guide"):
        ag._element_action("click_element", {"id": 3})
    assert scr.did == []


def test_drive_clicks_with_a_labelled_marker(setup):
    ag, scr, ui = setup
    assert ag._element_action("click_element", {"id": 3}) == "OK"
    assert scr.did == ["click_real"]
    assert any(c[0] == "flash" and c[2] == "Save" for c in ui.calls)


def test_changed_element_is_refused(setup):
    ag, scr, _ = setup
    ag.a11y = FakeA11y(changed=True)
    with pytest.raises(ValueError, match="changed"):
        ag._element_action("click_element", {"id": 3})
    assert scr.did == []


def test_permanent_delete_asks_first(setup):
    ag, scr, ui = setup
    with pytest.raises(RuntimeError, match="did not allow"):
        ag._computer("key", {"text": "shift+Delete"})
    assert ("confirm", "Permanently delete the selection (Shift+Delete)") in ui.calls and scr.did == []
