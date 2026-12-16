# Security

DeskPilot controls your mouse and keyboard and sends screenshots to Anthropic, so security reports matter.

## Reporting a vulnerability

Please report it privately with GitHub's **Report a vulnerability** button on the repository's **Security** tab. Don't open a public issue. Include steps to reproduce and what an attacker could do.

## What's in scope

- A web page or document that makes DeskPilot act against the user's request (prompt injection that gets past the confirmations or modes)
- Ways to make it act without confirmation where it should ask (send, buy, delete, change settings)
- API key exposure (logs, files, error messages)
- Dry-run or Guide mode performing real input

## What DeskPilot sends, and where

| What | To | When |
|---|---|---|
| Screenshots of your primary monitor | Anthropic | Each step of a task, and once when you start typing (cache pre-warm) |
| Your request and accessibility text of the active window | Anthropic | Each step |
| Nothing | Anyone else | Never; no telemetry |

Screenshots are never written to disk. History (`%APPDATA%\DeskPilot\history.jsonl`) holds request text, results and timings only; the error log (`deskpilot.log`) holds error messages. API keys and card numbers are masked in both. The API key is stored encrypted with Windows DPAPI (`%APPDATA%\DeskPilot\key.dat`), readable only by your Windows account, and only sent to Anthropic over HTTPS.

## Built-in protections

- Confirmations that go unanswered for 30 seconds cancel the action.
- Local checks that don't depend on the model (`deskpilot/safety.py`, `Agent._gate_actions`):
  - clicking a control whose accessible name is risky (Send, Buy, Pay, Submit, Delete, Install, Run, Confirm, Allow, Withdraw and others, plus common words in other languages), by element or by any pixel click, drag or mouse-up, with a fallback to the nearest named box for web pages;
  - Enter, or a typed line break, in a terminal or the Run box (runs a command), in a chat app, or in a field named like a message box (sends it);
  - key combinations that send, run or delete (Ctrl/Alt+Enter, Alt+S, Shift+Delete, Win+R, Win+X), normalised so every spelling is caught, also when held with `hold_key` or during a click;
  - typing into a password field, or text that looks like a card number or an API key / access token.
- An approval is single-use: a `confirm_action` approval covers one later risky action whose name it mentioned, within 20 seconds and the same task. Secrets and password fields are always asked separately.
- DeskPilot refuses to click its own windows or type into its own bar, so on-screen content can't pose as the user.
- Dry-run and Guide are enforced in the code that acts.
- Esc twice stops a task at any time, including while it waits to retry after a network error; `hold_key` is capped at 5 seconds and releases on Esc.
- The API key is kept in memory, not in the environment of the apps DeskPilot opens. The client always talks to `https://api.anthropic.com`, whatever `ANTHROPIC_BASE_URL` says.
- Keys, tokens and card numbers are masked (before any truncation) in history, run reports, task memory and the error log. Task memory never stores typed text.
- Text pasted for typing is marked to stay out of clipboard history and cloud clipboard, and the previous clipboard is restored.
- One instance at a time.

Known limits: the checks depend on accessible names. Unnamed web controls and misleading names can get past them; Claude's instructions to ask still apply.
