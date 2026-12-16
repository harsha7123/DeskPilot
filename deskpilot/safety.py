"""Local safety checks that don't rely on the model remembering to ask.

- Risky controls: clicking a button named Send, Buy, Pay, Delete... asks you first.
- Risky keys: Ctrl+Enter, Alt+S, Shift+Delete, Win+R and Win+X ask you first, however Claude spells them.
- Enter that runs a command (terminals, the Run box) or sends a message (chat apps, message fields) asks you first.
- Secrets: typing what looks like a card number, an API key or an access token asks you first.
- Redaction: keys, tokens and card numbers never reach the history, run reports, memory or the crash log.
"""
import re

RISKY_LABEL = re.compile(
    r"\b(send|send now|send money|request money|reply all|forward|buy|buy now|book now|pay|pay now|purchase|"
    r"place (your )?order|order now|checkout|check out|proceed to (checkout|payment)|continue to payment|"
    r"complete (purchase|order)|confirm( (payment|order|purchase|transfer))?|subscribe|unsubscribe|donate|"
    r"transfer|withdraw|submit|post|publish|share|tweet|upload|delete|delete forever|permanently delete|remove|"
    r"discard|empty (trash|recycle bin)|install|uninstall|run|run anyway|allow|approve|authori[sz]e|grant|"
    r"format|reset|factory reset|sign out|log out|deactivate|close account|"
    # the same in common other languages
    r"senden|enviar|envoyer|invia|verzenden|wyślij|kaufen|comprar|acheter|acquista|bezahlen|pagar|payer|paga|"
    r"löschen|eliminar|supprimer|elimina|verwijderen|bestellen|commander)\b"
    r"|भेजें|खरीदें|भुगतान|हटाएं", re.I)           # Hindi: no \b, which doesn't work after vowel marks
_KEY_ALIASES = {
    "return": "enter", "kp_enter": "enter", "control": "ctrl", "control_l": "ctrl", "control_r": "ctrl",
    "ctrl_l": "ctrl", "ctrl_r": "ctrl", "alt_l": "alt", "alt_r": "alt", "altgr": "alt", "shift_l": "shift",
    "shift_r": "shift", "super": "win", "super_l": "win", "super_r": "win", "meta": "win", "cmd": "win",
    "windows": "win", "win_l": "win", "win_r": "win", "winleft": "win", "winright": "win", "del": "delete",
    "kp_delete": "delete", "escape": "esc",
}
# Secrets: Anthropic, OpenAI, AWS, GitHub, Slack and Google keys, private key blocks.
_TOKENS = re.compile(
    r"sk-ant-[A-Za-z0-9_\-]{8,}|sk-(?:proj-)?[A-Za-z0-9_\-]{20,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}|"
    r"github_pat_[A-Za-z0-9_]{30,}|xox[abprs]-[A-Za-z0-9\-]{10,}|AIza[0-9A-Za-z_\-]{35}|"
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----")
_API_KEY = _TOKENS                     # kept for older callers
_DIGITS = re.compile(r"(?<!\d)(?:\d[ -]?){12,18}\d(?!\d)")
# Apps where Enter runs what was typed, and apps where Enter sends a message.
RUNS_COMMANDS = {"run box", "cmd.exe", "powershell.exe", "pwsh.exe", "windowsterminal.exe", "openconsole.exe", "conhost.exe",
                 "wt.exe", "bash.exe", "wsl.exe", "mintty.exe", "python.exe", "pythonw.exe", "putty.exe"}
SENDS_ON_ENTER = {"ms-teams.exe", "teams.exe", "slack.exe", "whatsapp.exe", "whatsapp.root.exe", "discord.exe",
                  "telegram.exe", "signal.exe", "messenger.exe", "zoom.exe", "skype.exe", "element.exe"}
_MESSAGE_FIELD = re.compile(r"message|chat|reply|comment|compose|write a|type a|post|tweet|send|search the web",
                            re.I)


def keyset(keys: str) -> set[str]:
    """'Control_L+Return' -> {'ctrl', 'enter'}: the same names whichever spelling Claude uses."""
    return {_KEY_ALIASES.get(k.strip().lower(), k.strip().lower()) for k in keys.split("+") if k.strip()}


def key_risk(keys: str) -> str | None:
    """Why pressing this key combination needs the user's OK, or None."""
    k = keyset(keys)
    if "enter" in k and k & {"ctrl", "alt"}:          # Shift+Enter is a new line, so it isn't gated
        return f"press {keys} (this usually sends a message)"
    if {"alt", "s"} <= k:
        return f"press {keys} (this sends mail in some apps)"
    if "delete" in k and "shift" in k:
        return "permanently delete the selection (Shift+Delete)"
    if "win" in k and k & {"r", "x"}:
        return f"press {keys} (opens the Run box or the admin menu, which can run commands)"
    return None


def enter_risk(process: str, field: str = "") -> str | None:
    """Why pressing Enter here needs the user's OK: it runs a command or sends a message. None if neither."""
    p = (process or "").lower()
    if p in RUNS_COMMANDS:
        return f"press Enter in {process} (this runs the command)"
    if p in SENDS_ON_ENTER:
        return f"press Enter in {process} (this sends the message)"
    if field and _MESSAGE_FIELD.search(field):
        return f'press Enter in "{field[:40]}" (this may send it)'
    return None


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
    return bool(label) and len(label) <= 60 and bool(RISKY_LABEL.search(label))


def risky_keys(keys: str) -> bool:
    return key_risk(keys) is not None


def secret_kind(text: str) -> str | None:
    """'an API key' / 'a card number' if the text holds one, else None."""
    if _TOKENS.search(text):
        return "an API key or access token"
    if any(_luhn(m.group(0)) for m in _DIGITS.finditer(text)):
        return "a card number"
    return None


def redact(value):
    """Mask API keys and card numbers in strings, lists and dicts (for files on disk)."""
    if isinstance(value, str):
        value = _TOKENS.sub("(key hidden)", value)
        return _DIGITS.sub(lambda m: "••••(hidden)" if _luhn(m.group(0)) else m.group(0), value)
    if isinstance(value, list):
        return [redact(v) for v in value]
    if isinstance(value, dict):
        return {k: redact(v) for k, v in value.items()}
    return value
