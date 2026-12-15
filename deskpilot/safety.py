"""Local safety checks that don't rely on the model remembering to ask.

- Risky controls: clicking a button named Send, Buy, Pay, Delete... asks you first.
- Risky keys: Ctrl+Enter (sends mail and chat messages in most apps) asks you first.
- Secrets: typing what looks like a card number or an API key asks you first.
- Redaction: API keys and card numbers never reach the history file or the crash log.
"""
import re

RISKY_LABEL = re.compile(
    r"\b(send|send now|reply all|buy|buy now|pay|pay now|purchase|place (your )?order|order now|checkout|"
    r"check out|complete (purchase|order)|confirm (payment|order|purchase)|subscribe|donate|transfer|"
    r"submit|post|publish|share|tweet|delete|delete forever|permanently delete|remove|empty (trash|recycle bin)|"
    r"uninstall|format|reset|factory reset|sign out|log out|deactivate|close account)\b", re.I)
RISKY_KEYS = re.compile(r"^(ctrl|control)\+(return|enter)$|^(alt)\+s$", re.I)   # send in mail/chat apps
_API_KEY = re.compile(r"sk-ant-[A-Za-z0-9_\-]{8,}")
_DIGITS = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")


def _luhn(number: str) -> bool:
    d = [int(c) for c in number if c.isdigit()]
    if not 13 <= len(d) <= 19:
        return False
    total = 0
    for i, n in enumerate(reversed(d)):
        if i % 2:
            n = n * 2 - 9 if n > 4 else n * 2
        total += n
    return total % 10 == 0


def risky_label(label: str) -> bool:
    return bool(label) and len(label) <= 40 and bool(RISKY_LABEL.search(label))


def risky_keys(keys: str) -> bool:
    return bool(RISKY_KEYS.match(keys.replace(" ", "")))


def secret_kind(text: str) -> str | None:
    """'an API key' / 'a card number' if the text holds one, else None."""
    if _API_KEY.search(text):
        return "an API key"
    if any(_luhn(m.group(0)) for m in _DIGITS.finditer(text)):
        return "a card number"
    return None


def redact(value):
    """Mask API keys and card numbers in strings, lists and dicts (for files on disk)."""
    if isinstance(value, str):
        value = _API_KEY.sub("sk-ant-…(hidden)", value)
        return _DIGITS.sub(lambda m: "••••(hidden)" if _luhn(m.group(0)) else m.group(0), value)
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, dict):
        return {k: redact(v) for k, v in value.items()}
    return value
