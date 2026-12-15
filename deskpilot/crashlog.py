"""Crash log and single instance.

Unexpected errors from any thread (and from Tk callbacks) go to %APPDATA%\\DeskPilot\\deskpilot.log instead of
vanishing, with API keys and card numbers masked. The log is capped at about 1 MB (one old copy is kept).
"""
import ctypes
import os
import sys
import threading
import time
import traceback

from .history import DIR
from .safety import redact

FILE = os.path.join(DIR, "deskpilot.log")
MAX_BYTES = 1_000_000
_mutex = None


def write(message: str) -> None:
    try:
        os.makedirs(os.path.dirname(FILE), exist_ok=True)
        if os.path.exists(FILE) and os.path.getsize(FILE) > MAX_BYTES:
            os.replace(FILE, FILE + ".1")
        with open(FILE, "a", encoding="utf-8") as f:
            f.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {redact(message).rstrip()}\n")
    except OSError:
        pass


def exception(where: str, exc: BaseException) -> None:
    write(f"{where}: " + "".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))


def install(root=None) -> None:
    """Log uncaught errors from the main thread, worker threads and Tk callbacks."""
    def main_hook(t, e, tb):
        exception("uncaught", e)
        sys.__excepthook__(t, e, tb)

    sys.excepthook = main_hook
    threading.excepthook = lambda a: exception(f"thread {a.thread.name if a.thread else '?'}", a.exc_value)
    if root is not None:
        root.report_callback_exception = lambda t, e, tb: exception("ui", e)


def already_running(name: str = "Local\\DeskPilot.SingleInstance") -> bool:
    """True if another DeskPilot is open (two copies would fight over the mouse and keyboard)."""
    global _mutex
    k32 = ctypes.windll.kernel32
    k32.CreateMutexW.restype = ctypes.c_void_p
    handle = k32.CreateMutexW(None, False, name)
    if k32.GetLastError() == 183:          # ERROR_ALREADY_EXISTS
        k32.CloseHandle(ctypes.c_void_p(handle))
        return True
    _mutex = handle                        # held for the life of the process
    return False
