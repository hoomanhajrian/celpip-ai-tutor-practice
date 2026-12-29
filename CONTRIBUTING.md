# Contributing

Thanks for helping make CELPIP practice better for everyone. Many people preparing for CELPIP can't afford a tutor, and every fix, sample answer or bug report makes this app more useful to them. You don't need to be a programmer to help.

## Ways to help

**No coding needed**
- **Compare grades with your real result.** If you took CELPIP after practising here, open an issue saying how the app's levels compared with your official scores. This is the most useful feedback for making grading precise. Leave out anything personal.
- **Report a wrong answer.** If a Reading or Listening question is marked wrong when you're sure you were right, open an issue with the question and why.
- **Improve the Guide.** Suggest better sample answers, clearer "why this level" notes, or new tips for any task.
- **Report confusing screens**, and anything that doesn't work on your computer or browser.
- **Tell us where the app differs from your real test**: timers, how the audio plays, the Writing spell checker, the screens. The app should give exactly the help the real test gives, no more and no less.

**Code**
- **Windows and macOS.** The app has only been tested on Linux: `install.ps1` and `run.bat` have never been run on Windows, and `install.sh` has never been run on macOS. Test them there and fix what breaks, including the Desktop shortcuts the installers make (Linux has a desktop icon: `scripts/install_launcher.sh`).
- **Grading precision.** Rubric wording in `app/rubrics/`, rules in `app/services/grading.py`. Back changes with evidence: before-and-after results from `scripts/calibrate.py` on samples with known official scores.
- **Accessibility.** Keyboard use, screen readers and contrast in both themes.
- **Speaking feedback.** Pronunciation is judged only indirectly, from the transcript and timing (see the README). Better local signals are welcome.
- **More practice variety.** Topic themes live in `app/prompts.py`.
- **Spell checker.** It matches the real test's (`app/services/spelling.py`, `static/js/spellcheck.js`): underlines and up to four suggestions, no autocorrect, no grammar or capitals. Better suggestions are welcome; more checking isn't. The word list is generated: change `scripts/build_spelling_words.py`, not `app/content/spelling/words.txt`.

Before you start something big, open an issue to discuss it, so nobody does the same work twice.

## Setting up

```bash
git clone <your fork>
cd celpip-ai-tutor-practice
./install.sh        # guided setup: packages in .venv, speech models, AI sign-in, shortcut (asks before each)
```

Or set it up by hand:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/download_models.py    # optional: Whisper + Kokoro, needed for Speaking and Listening audio
CELPIP_SKIP_SETUP=1 ./run.sh                   # starts on http://127.0.0.1:8000 without the guided setup
```

On Windows, use `run.bat` (it runs `install.ps1` the first time) and `.venv\Scripts\python` instead (see README → Install and start). Requirements and supported systems are in the README. The options in `.env` are listed in [`.env.example`](.env.example); add new ones there, commented out with an example, and to the table in the README.

To try changes without touching your own practice, run a second copy on a scratch data folder:

```bash
CELPIP_DATA_DIR=/tmp/celpip-dev CELPIP_PORT=8001 CELPIP_DISABLE_FILLER=1 CELPIP_SKIP_SETUP=1 ./run.sh
```

Connect Claude or Gemini with **your own** account (README → Connect Claude or Gemini). Most work doesn't need an AI at all: the tests replace it with a fake.

Run the tests before opening a pull request:

```bash
.venv/bin/python -m pytest -q
node --input-type=module --check < static/js/views/writing.js   # syntax check for a front-end module you changed
```

Tests never call Claude or Gemini and cost nothing. The front-end tests in `tests/js/` run with Node.js and are skipped if it isn't installed. Please add tests for new behaviour.

## Ground rules

These keep the app safe and private for the people who use it.

1. **It stays local.** The app listens on `127.0.0.1` only and refuses other computers and other websites (`app/security.py`, `tests/test_privacy.py`). Don't add network listeners, CORS, remote logins or tracking. Don't load scripts, fonts or styles from the internet: everything is served from `static/`.
2. **Everyone uses their own Claude or Google account.** Never add keys, tokens, account details or a shared account to the code. The app must never read, copy or store Claude Code, Anthropic CLI or Antigravity credentials, and each profile signs in with its own account.
3. **Never commit personal data.** `data/` (answers, recordings, scores) and `.env` are gitignored; keep it that way. Check `git status` before you commit.
4. **Show model output as text.** Anything Claude or Gemini writes goes into the page with `textContent` (the `h()` helper in `static/js/dom.js`), never `innerHTML`.
5. **Original content only.** Don't copy official CELPIP test questions, sample answers or other copyrighted material into the Guide or prompts. Share officially scored responses only if they are your own. Bundled third-party data needs a licence that allows it and its notice beside it, like `app/content/spelling/COPYRIGHT`.
6. **No build step.** The front end is plain JavaScript modules and CSS. Keep it that way so anyone can read and change it.
7. **Match the real test.** Timers, audio that plays once, the Notes box (scratch paper: never graded, no spell check) and the Writing spell checker copy the real CELPIP test. Don't add help the real test doesn't give (autocorrect, grammar checks, replaying audio in a test), and don't take away help it does give.

## Pull requests

By opening a pull request, you agree that your contribution is shared under the project's [MIT License](LICENSE).

- Keep each pull request to one change, and explain what it does and why.
- Include a screenshot for visible changes, in light and dark mode.
- Make sure `pytest` passes.

## Security problems

Please don't report security problems in a public issue. Use **Report a vulnerability** on the repository's **Security** tab, so the problem can be fixed before it's widely known.
