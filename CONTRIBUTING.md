# Contributing

Pull requests are welcome.

## Setup

```powershell
git clone https://github.com/harsha7123/Skydive_re.git
cd Skydive_re
python -m pip install -e ".[dev]"
python -m pytest
```

## Rules that keep it safe to run on people's PCs

- **Tests run offline.** Use the fake API in `tests/conftest.py`. No test may call the real Anthropic API or need a key.
- **Tests post no real input.** Use the recording screen in `tests/test_modes.py` for anything that clicks or types. Reading the screen and the accessibility tree is fine.
- **Tests stay silent and private.** Spoken replies are off in tests, and history goes to a temporary file.
- **Never log or print API keys**, not even part of one.
- **Safety stays in code, not only in the prompt.** Modes, confirmations and the element re-check are enforced in the executor.
- **Keep the UI quiet**: system colours, one accent (system blue), no gradients.

## Before you open a PR

```powershell
python -m compileall -q deskpilot
python -m pytest
deskpilot doctor
```

Describe what you changed and how you checked it. CI runs the same tests on Windows.
