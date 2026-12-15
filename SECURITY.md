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
- Local checks that don't depend on the model: clicking a control named Send, Buy, Pay, Place order, Submit, Post, Delete and similar (by accessibility name, for listed elements and plain pixel clicks), pressing Ctrl+Enter or Shift+Delete, and typing what looks like a card number or an API key all ask first.
- Dry-run and Guide are enforced in the code that acts.
- Esc twice stops a task at any time, including while it waits to retry after a network error.
- One instance at a time.
