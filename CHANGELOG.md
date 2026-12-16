# Changelog

## 0.8.1

- Fix: the "Allow this?" panel now grows to fit long messages. A two-line safety prompt, such as "Press Enter in powershell.exe (this runs the command)", used to cover the Cancel and Allow buttons.
- `deskpilot inspect` lists steps in the order they started.
- README: screenshots of task memory, the run report, and the Enter and password checks.

## 0.8.0

Security (from a review of every way an action could skip a check):
- Enter, or a typed line break, now asks first in terminals, the Run box, chat apps and message fields. Before, a command typed into PowerShell or the Run box ran without a prompt.
- Key combinations are normalised, so every spelling is checked (`Control_L+Return`, `ctrl+KP_Enter`, `shift+del`), including `hold_key` and keys held during a click. Win+R and Win+X ask first.
- Every kind of click is checked against risky button names: triple-click, drag, mouse-down/up, not only single and double clicks. Web "buttons" without a real button role are found too.
- More risky names (Install, Run, Confirm, Allow, Withdraw, Unsubscribe...) and common words in other languages.
- Approvals are single-use and tied to what was approved, and never carry over to the next task. Before, one approval let every risky action through for 20 seconds.
- DeskPilot refuses to click its own window or type into its own bar.
- Typing into password fields always asks. OpenAI, AWS, GitHub, Slack and Google tokens are caught and masked, and masking now happens before text is shortened.
- The API key is no longer put in the environment of apps DeskPilot opens, and requests always go to api.anthropic.com.
- Pasted text stays out of clipboard history, and the clipboard is restored afterwards. `hold_key` is capped at 5 s and lets go on Esc. The installer wipes the key from memory.

Faster and cheaper:
- Unchanged screens are described in one line instead of being sent again (about 1,000 tokens each).
- Waits only until the screen stops changing after an action (about 150 ms) instead of a fixed pause.
- Task memory: steps from a similar earlier task are given to Claude as a hint (never typed text). `--no-memory` turns it off.

## 0.7.0

- **Run reports.** Every task saves a step-by-step record: each model turn (model, thinking time, tokens) and each action (what it did, how long, whether it worked), with an estimated cost. `deskpilot inspect` prints the latest with the slowest action and what would make it faster; `--run 2` shows the one before. Kept locally, last 50, secrets masked, no screenshots.
- **Releases.** Pushing a version tag runs the tests and publishes a GitHub release with a ZIP, so there is a download for people without git.
- The repository is now `harsha7123/DeskPilot` (it was `Skydive_re`; old links redirect).

## 0.6.0

- Keeps going through network trouble: retries connection drops, timeouts, rate limits and busy or failing servers for about 4 minutes, and tells Claude which actions already ran when a stream breaks.
- Never loses a task: a task cut off by a crash, restart or power cut comes back in the bar at the next start.
- Local safety checks: asks before clicking Send, Buy, Pay, Delete and similar buttons, before Ctrl+Enter, and before typing an API key or card number. Unanswered prompts cancel after 30 seconds.
- API key encrypted with Windows DPAPI; secrets masked in history and the error log; one copy at a time.

## 0.5.0

- Auto model switching: Haiku 5.5, Sonnet 5.5 or Opus 5.5 for each task, moving up by itself when a task turns out harder.

## 0.4.0 and earlier

- Accessibility-tree clicks, starting before you finish typing, cache pre-warm, Apple-style glass UI, instant commands, Drive / Dry-run / Guide modes, voice replies, history, installer, tests and CI.
