"""The bar and panels build, switch state, and stay out of Claude's screenshots."""
import ctypes
import time

import pytest

from deskpilot import history


class FakeSpeaker:
    enabled = True


class FakeAgent:
    busy = drafting = False
    mode, tier, speaker = "Drive", "Fast", FakeSpeaker()
    def prewarm(self, text=''): pass
    def stop(self): pass
    def resume(self): pass


@pytest.fixture
def ui(screen):
    import tkinter as tk
    from deskpilot.ui import UI
    for attempt in range(3):          # Tk occasionally fails to read init.tcl on CI runners; it works on retry
        try:
            u = UI(screen)
            break
        except tk.TclError:
            if attempt == 2:
                raise
            time.sleep(0.5)
    u.agent = FakeAgent()
    u.sync_from_agent()
    yield u
    u.root.destroy()


def _pump(u, seconds=0.2):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        u.root.update()
        time.sleep(0.01)


def test_states_switch_buttons(ui):
    ui.working(); _pump(ui)
    assert ui.stop_btn.winfo_ismapped() and ui.go_btn.winfo_ismapped()
    ui.paused("mouse"); _pump(ui)
    assert ui.resume_btn.winfo_ismapped() and not ui.go_btn.winfo_ismapped()
    assert "Paused" in ui.note_var.get()
    ui.idle("1.0s"); _pump(ui)
    assert ui.mode == "done" and not ui.stop_btn.winfo_ismapped()


def test_log_shows_the_card(ui):
    ui.log("you", "open notepad")
    ui.log("claude", "Done.")
    _pump(ui)
    assert ui.card_shown
    assert ui.logbox.get("1.0", "end").strip() == "open notepad\nDone."


def test_mode_choice_reaches_agent(ui):
    ui._set_mode_choice("Guide")
    assert ui.agent.mode == "Guide" and ui.mode_btn.text == "Guide ▾"


def test_overlay_is_hidden_from_capture(ui):
    from deskpilot.ui import _hwnd
    aff = ctypes.c_uint()
    ctypes.windll.user32.GetWindowDisplayAffinity(_hwnd(ui.overlay), ctypes.byref(aff))
    assert aff.value == 0x11


def test_history_panel_lists_tasks(ui):
    history.record({"text": "open calculator", "mode": "Drive", "seconds": 3.2, "first_action_s": 1.1,
                    "tokens": {"in": 1, "cached": 2, "out": 3}, "result": "Opened it."})
    ui.show_history(); _pump(ui)
    panels = [w for w in ui.root.winfo_children() if w.winfo_ismapped()]
    texts = [c.get("1.0", "end") for p in panels for c in p.winfo_children() if c.winfo_class() == "Text"]
    assert any("open calculator" in t and "first action 1.1 s" in t for t in texts)


def test_interrupted_task_waits_for_enter(ui):
    """Putting a cut-off task back in the bar must not start it early (it isn't the user typing)."""
    calls = []
    ui.agent.draft = calls.append
    ui.agent.start = calls.append
    ui.early_start = True
    ui.offer_retry("Open Notepad and write a shopping list")
    _pump(ui, ui.PAUSE_TO_START + 0.6)
    assert ui.entry.get() == "Open Notepad and write a shopping list" and calls == []
    ui._send()
    assert calls == ["Open Notepad and write a shopping list"]


def test_confirm_panel_grows_for_long_text(ui):
    """A long safety message wraps; the panel must grow so Cancel / Allow stay visible."""
    short, _ = ui._wrapped_lines("Send the email to Sam", ui.font(12, "bold"), 496)
    long_, line_h = ui._wrapped_lines("Press Enter in powershell.exe (this runs the command) and some more words",
                                      ui.font(12, "bold"), 496)
    assert short == 1 and long_ >= 2 and line_h > 10
    before = set(ui.root.winfo_children())
    ui._confirm("Press Enter in powershell.exe (this runs the command) and some more words", 5, lambda ok: None)
    _pump(ui)
    panel = (set(ui.root.winfo_children()) - before).pop()
    assert panel.winfo_height() >= 132 + line_h, "taller than the one-line panel"
    panel.destroy()
