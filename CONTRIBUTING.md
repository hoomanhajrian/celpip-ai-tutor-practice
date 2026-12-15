# Contributing

Thanks for helping make CELPIP practice better for everyone. Many people preparing for CELPIP can't afford a tutor, and every fix, sample answer or bug report makes this app more useful to them. You don't need to be a programmer to help.

## Ways to help

**No coding needed**
- **Compare grades with your real result.** If you took CELPIP after practising here, open an issue saying how the app's levels compared with your official scores. This is the most useful feedback for making grading precise. Leave out anything personal.
- **Report a wrong answer.** If a Reading or Listening question is marked wrong when you're sure you were right, open an issue with the question and why.
- **Improve the Guide.** Suggest better sample answers, clearer "why this level" notes, or new tips for any task.
- **Report confusing screens**, and anything that doesn't work on your computer or browser.

**Code**
- **Windows and macOS.** The app has only been tested on Linux, and `run.bat` has never been run on Windows. Test them there, fix what breaks, and add a desktop icon like the Linux one (`scripts/install_launcher.sh`).
- **Grading precision.** Rubric wording in `app/rubrics/`, rules in `app/services/grading.py`. Back changes with evidence: before-and-after results from `scripts/calibrate.py` on samples with known official scores.
- **Accessibility.** Keyboard use, screen readers and contrast in both themes.
- **Speaking feedback.** Pronunciation is judged only indirectly, from the transcript and timing (see the README). Better local signals are welcome.
- **More practice variety.** Topic themes live in `app/prompts.py`.

Before you start something big, open an issue to discuss it, so nobody does the same work twice.

## Setting up

```bash
git clone <your fork>
cd celpip-claude-tutor-practice
./run.sh                                       # creates .venv, installs, starts on http://127.0.0.1:8000
.venv/bin/python scripts/download_models.py    # optional: Whisper + Kokoro, needed for Speaking and Listening audio
```

On Windows, use `run.bat` and `.venv\Scripts\python` instead (see README → Install and start). Requirements and supported systems are in the README.

Connect Claude with **your own** account (README → Connect Claude). Most work doesn't need Claude at all: the tests replace it with a fake.

Run the tests before opening a pull request:

```bash
.venv/bin/python -m pytest -q
```

Tests never call Claude and cost nothing. Please add tests for new behaviour.

## Ground rules

These keep the app safe and private for the people who use it.

1. **It stays local.** The app listens on `127.0.0.1` only and refuses other computers and other websites (`app/security.py`, `tests/test_privacy.py`). Don't add network listeners, CORS, remote logins or tracking. Don't load scripts, fonts or styles from the internet: everything is served from `static/`.
2. **Everyone uses their own Claude account.** Never add keys, tokens, account details or a shared account to the code. The app must never read, copy or store Claude Code or Anthropic CLI credentials.
3. **Never commit personal data.** `data/` (answers, recordings, scores) and `.env` are gitignored; keep it that way. Check `git status` before you commit.
4. **Show model output as text.** Anything Claude writes goes into the page with `textContent` (the `h()` helper in `static/js/dom.js`), never `innerHTML`.
5. **Original content only.** Don't copy official CELPIP test questions, sample answers or other copyrighted material into the Guide or prompts. Share officially scored responses only if they are your own.
6. **No build step.** The front end is plain JavaScript modules and CSS. Keep it that way so anyone can read and change it.

## Pull requests

By opening a pull request, you agree that your contribution is shared under the project's [MIT License](LICENSE).

- Keep each pull request to one change, and explain what it does and why.
- Include a screenshot for visible changes, in light and dark mode.
- Make sure `pytest` passes.

## Security problems

Please don't report security problems in a public issue. Use **Report a vulnerability** on the repository's **Security** tab, so the problem can be fixed before it's widely known.
