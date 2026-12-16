"""`deskpilot doctor`: checks the setup and says what to fix, in plain words. Clicks nothing."""
import importlib
import os
import platform
import sys
import time

OK, BAD, WARN = "  ✓ ", "  ✗ ", "  ! "


def run() -> int:
    problems = 0
    print("DeskPilot doctor\n")

    print("System")
    if platform.system() != "Windows":
        print(BAD + f"{platform.system()} isn't supported; DeskPilot runs on Windows 10/11.")
        problems += 1
    else:
        print(OK + f"Windows {platform.release()} ({platform.version()})")
    v = sys.version_info
    if v < (3, 10):
        print(BAD + f"Python {v.major}.{v.minor}: install Python 3.10 or newer from python.org.")
        problems += 1
    else:
        print(OK + f"Python {v.major}.{v.minor}.{v.micro}")

    print("\nLibraries")
    for mod, pkg in (("anthropic", "anthropic"), ("pyautogui", "pyautogui"), ("mss", "mss"),
                     ("pynput", "pynput"), ("PIL", "pillow"), ("uiautomation", "uiautomation")):
        try:
            m = importlib.import_module(mod)
            print(OK + f"{pkg} {getattr(m, '__version__', '')}".rstrip())
        except Exception:
            print(BAD + f"{pkg} is missing: run  python -m pip install {pkg}")
            problems += 1
    if problems:
        print("\nFix the items above, then run  deskpilot doctor  again.")
        return 1

    print("\nScreen")
    from .screen import Screen
    s = Screen()
    t = time.perf_counter(); s.screenshot(); ms = (time.perf_counter() - t) * 1000
    print(OK + f"{s.width}x{s.height} display, Claude sees {s.sw}x{s.sh}; screenshot in {ms:.0f} ms")

    print("\nAccessibility (UI Automation)")
    try:
        from .a11y import Accessibility
        t = time.perf_counter(); out = Accessibility(s).list(); ms = (time.perf_counter() - t) * 1000
        print(OK + f"{out.splitlines()[0]} ({ms:.0f} ms)")
    except Exception as e:
        print(WARN + f"Couldn't read the accessibility tree ({e}). Clicks fall back to screenshots.")

    print("\nVoice")
    try:
        import comtypes.client
        comtypes.client.CreateObject("SAPI.SpVoice")
        print(OK + "Spoken replies: Windows voice available")
    except Exception:
        print(WARN + "No Windows voice found; replies will be text only.")
    print(OK + "Voice input: press 🎤 (Windows voice typing, Win+H). Turn it on in Settings > Time & language > Speech if needed.")

    print("\nAnthropic API key")
    from . import keys
    key = keys.load()
    if not key:
        print(BAD + "No key found. Run  deskpilot  and paste it when asked, or run install.ps1.")
        return 1
    print(OK + "Key found (not shown)")
    if keys.legacy_key():
        print(WARN + "A key is also stored in plain text in your user environment variables. To keep only the "
                     "encrypted copy, open DeskPilot > ••• > Change API key, then run in PowerShell:\n"
                     '      [Environment]::SetEnvironmentVariable("ANTHROPIC_API_KEY", $null, "User")')
    elif os.path.exists(keys.FILE):
        print(OK + "Key stored encrypted (Windows DPAPI, readable only by your account)")
    err = keys.check(key)
    if err:
        print(BAD + err + " Create a new key at https://platform.claude.com/keys/api-keys")
        return 1
    print(OK + "Key accepted by Anthropic; Claude Opus 5.5 is available")
    import anthropic
    from .router import LEVELS
    client = anthropic.Anthropic(api_key=key, base_url="https://api.anthropic.com")
    for level in ("light", "standard"):
        m = LEVELS[level]
        try:
            client.models.retrieve(m["model"])           # free: only looks the model up
            print(OK + f"{m['label']} is available (used by Auto for {level} tasks)")
        except Exception:
            print(WARN + f"{m['label']} isn't available to this key; use a pinned speed (Fast, Fastest, "
                         "Careful) instead of Auto:  deskpilot --tier Fast")
    print("\nAll set. Start DeskPilot with:  deskpilot")
    return 0
