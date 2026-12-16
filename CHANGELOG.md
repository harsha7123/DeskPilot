# Changelog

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
