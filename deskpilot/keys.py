"""Finding and saving the Anthropic API key.

A key entered in DeskPilot is stored encrypted with Windows DPAPI in %APPDATA%\\DeskPilot\\key.dat: only your
Windows account on this PC can decrypt it, and it is never written anywhere in plain text.

Lookup order: ANTHROPIC_API_KEY (or ANTHROPIC_AUTH_TOKEN) already set for this process, then key.dat, then a key
saved in the user environment (HKCU\\Environment, e.g. by `setx`), which older versions used.
"""
import ctypes
import ctypes.wintypes as wt
import os
import winreg

NAME = "ANTHROPIC_API_KEY"
FILE = os.path.join(os.environ.get("APPDATA", os.path.expanduser("~")), "DeskPilot", "key.dat")
_ENTROPY = b"DeskPilot API key v1"


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _blob(data: bytes) -> _Blob:
    buf = ctypes.create_string_buffer(data, len(data))
    return _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))


def _dpapi(data: bytes, encrypt: bool) -> bytes:
    crypt = ctypes.windll.crypt32
    out, src, ent = _Blob(), _blob(data), _blob(_ENTROPY)
    fn = crypt.CryptProtectData if encrypt else crypt.CryptUnprotectData
    desc = "DeskPilot" if encrypt else None                        # 0x1 = CRYPTPROTECT_UI_FORBIDDEN
    if not fn(ctypes.byref(src), desc, ctypes.byref(ent), None, None, 0x1, ctypes.byref(out)):
        raise OSError("Windows couldn't " + ("encrypt" if encrypt else "decrypt") + " the key")
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        ctypes.windll.kernel32.LocalFree(out.pbData)


def _from_file() -> str | None:
    try:
        with open(FILE, "rb") as f:
            return _dpapi(f.read(), encrypt=False).decode() or None
    except (OSError, UnicodeDecodeError):
        return None


def legacy_key() -> str | None:
    """A key in the user environment (plain text in the registry), if any."""
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as k:
            val, _ = winreg.QueryValueEx(k, NAME)
            return val or None
    except OSError:
        return None


_current: str | None = None      # the key in use; kept in memory, never put in the environment, so apps that
                                 # DeskPilot opens don't inherit it


def load() -> str | None:
    """Find the key: your environment, then the encrypted file, then an old plain-text copy."""
    global _current
    if os.environ.get(NAME) or os.environ.get("ANTHROPIC_AUTH_TOKEN"):
        _current = os.environ.get(NAME)
        return _current
    _current = _from_file() or legacy_key()
    return _current


def current() -> str | None:
    return _current


def save(key: str) -> None:
    """Encrypt and store the key (never in plain text), and use it from now on."""
    key = key.strip()
    os.makedirs(os.path.dirname(FILE), exist_ok=True)
    tmp = FILE + ".tmp"
    with open(tmp, "wb") as f:
        f.write(_dpapi(key.encode(), encrypt=True))
    os.replace(tmp, FILE)                    # never leaves a half-written key behind
    global _current
    _current = key


def forget() -> None:
    try:
        os.remove(FILE)
    except OSError:
        pass
    global _current
    _current = None


def check(key: str) -> str | None:
    """Returns None if the key works, else a short reason. Free call: it only looks up a model."""
    import anthropic
    try:
        anthropic.Anthropic(api_key=key.strip(), base_url="https://api.anthropic.com").models.retrieve("claude-opus-5-5")
        return None
    except anthropic.AuthenticationError:
        return "That key was rejected (invalid or revoked)."
    except anthropic.PermissionDeniedError:
        return "That key has no access to Claude Opus 5.5."
    except anthropic.APIConnectionError:
        return "Couldn't reach the Anthropic API. Check your internet connection."
    except Exception as e:
        return f"Couldn't check the key: {e}"
