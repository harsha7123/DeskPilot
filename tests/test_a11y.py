"""Reads (never clicks) the accessibility tree of a native dialog the test opens in its own process
(DeskPilot deliberately ignores its own windows)."""
import ctypes
import subprocess
import sys
import time

import pytest

from deskpilot import a11y
from deskpilot.a11y import Accessibility

TITLE = "DeskPilot a11y test"
DIALOG = f'import ctypes; ctypes.windll.user32.MessageBoxW(0, "Save the report?", "{TITLE}", 1)'


def test_lists_and_rechecks_real_buttons(screen, monkeypatch):
    proc = subprocess.Popen([sys.executable, "-c", DIALOG])
    try:
        # Windows may not bring a new process to the front, so aim at the dialog by title.
        find = lambda: ctypes.windll.user32.FindWindowW(None, TITLE)
        end = time.monotonic() + 10
        while not find() and time.monotonic() < end:
            time.sleep(0.2)
        if not find():
            pytest.skip("the test dialog didn't open")
        monkeypatch.setattr(a11y, "target_window", find)
        acc = Accessibility(screen)
        t = time.perf_counter()
        out = acc.list()
        assert time.perf_counter() - t < acc.budget_s + 1
        assert out.startswith(f'Window: "{TITLE}"')
        assert 'button "OK"' in out and 'button "Cancel"' in out
        i = next(ln.split()[0] for ln in out.splitlines()[1:] if '"Cancel"' in ln)
        x, y, name = acc.verify(i)
        assert name == "Cancel" and x > 0 and y > 0
    finally:
        proc.kill()
