"""Finding and saving the Anthropic API key.

The key lives in the user's Windows environment (HKCU\\Environment\\ANTHROPIC_API_KEY), the same place
`setx` or the installer puts it. Reading it from there also works in terminals opened before it was set.
"""
import ctypes
import os
import winreg

NAME = "ANTHROPIC_API_KEY"


def load() -> str | None:
    """Put the saved key into this process's environment if it isn't there yet."""
    if os.environ.get(NAME) or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        return os.environ.get(NAME)
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            val, _ = winreg.QueryValueEx(k, NAME)
    except OSError:
        return None
    if val:
        os.environ[NAME] = val
    return val or None


def save(key: str) -> None:
    key = key.strip()
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment", 0, winreg.KEY_SET_VALUE) as k:
        winreg.SetValueEx(k, NAME, 0, winreg.REG_SZ, key)
    os.environ[NAME] = key
    # Tell Windows the environment changed so newly opened apps see it.
    HWND_BROADCAST, WM_SETTINGCHANGE, SMTO_ABORTIFHUNG = 0xFFFF, 0x1A, 0x2
    ctypes.windll.user32.SendMessageTimeoutW(HWND_BROADCAST, WM_SETTINGCHANGE, 0, "Environment",
                                             SMTO_ABORTIFHUNG, 2000, None)


def check(key: str) -> str | None:
    """Returns None if the key works, else a short reason. Free call: it only looks up a model."""
    import anthropic
    try:
        anthropic.Anthropic(api_key=key.strip()).models.retrieve("claude-opus-5-5")
        return None
    except anthropic.AuthenticationError:
        return "That key was rejected (invalid or revoked)."
    except anthropic.PermissionDeniedError:
        return "That key has no access to Claude Opus 5.5."
    except anthropic.APIConnectionError:
        return "Couldn't reach the Anthropic API. Check your internet connection."
    except Exception as e:
        return f"Couldn't check the key: {e}"
