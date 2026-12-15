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

Screenshots are never written to disk. History (`%APPDATA%\DeskPilot\history.jsonl`) holds request text, results and timings only. The API key is stored in your Windows user environment (`HKCU\Environment`) and only sent to Anthropic.
