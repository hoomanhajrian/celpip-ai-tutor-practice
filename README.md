# CELPIP Claude Tutor Practice

`celpip-claude-tutor-practice`

A local practice app for all four sections of CELPIP-General, powered by Claude and built around a target of level 9 or higher (CLB 9+).

- **Writing**: Task 1 (email, 27 min) and Task 2 (survey, 26 min). Live countdown, word count, spell-check off (as on the real test), drafts saved automatically.
- **Speaking**: all 8 tasks plus the practice task, with the official preparation and speaking times. Recording starts automatically after the beep and stops when time runs out. Task 5 includes the choose-then-persuade steps. Tasks 3, 4 and 8 come with a picture that Claude draws.
- **Reading**: Parts 1–4 with the official question counts and timers, inline drop-down blanks, and the Part 2 diagram drawn as a table.
- **Listening**: Parts 1–6. The audio is spoken by local Kokoro voices (a different voice for each speaker) and plays once only. Questions are timed.
- **Timers**: every timed page has **Start**, **Pause** and **Reset**. While a timer is paused, the task is hidden, so pausing can't buy extra time. In Speaking, Pause also pauses the recording, and Reset deletes it and starts over.
- **30-day plan**: five items a day (one Listening part, one Reading part, one Writing task, two Speaking tasks) in official test order, about 75 minutes. Over the month you practise every part and task type several times (150 items). See [The 30-day plan](#the-30-day-plan).
- **Guide**: sample answers at levels 5, 7, 9 and 11 for every Writing and Speaking task, with dimension scores, why each sample earns its level and how to reach the next one. Each task also has a template: the structure, a fill-in skeleton and a table showing the same sentence at levels 7, 9 and 11. Reading and Listening get score tables and strategies.
- **Progress**: a dashboard of your level against the target, with trend charts and your weakest dimensions. A **Mistake bank** with rewrite drills and a **History** of every attempt.

**This is a community project, and contributions are welcome**, whether or not you code. See [Contributing](#contributing).

## What runs where

| Part | Runs on |
|---|---|
| Web app, database (SQLite), timers, recording | Your computer |
| Speech-to-text for Speaking (faster-whisper `small.en`) | Your computer (CPU) |
| Listening voices (Kokoro) | Your computer (CPU) |
| Task generation and grading | Claude (`claude-opus-5-5` by default), through Claude Code on your subscription or the Claude API |

Your recordings and answers stay in `data/`. Only text (task prompts, your written answers, your speech **transcripts**) is sent to Claude. Audio never leaves your machine.

## Privacy and your Claude account

**Only you can open the app.** It listens on your computer only (`127.0.0.1`) and refuses:
- connections from other computers, even on your own network;
- requests from other websites open in your browser, so a web page can't read your answers or start grading on your Claude account;
- other web addresses that point at your computer (a trick called DNS rebinding).

The app has no login because nobody else can reach it. Don't expose it through a proxy or tunnel. The rules are in `app/security.py` and tested in `tests/test_privacy.py`.

**It uses your own Claude account.** Each copy of the app uses the Claude account signed in on the computer it runs on: your Claude Code login (Option A below) or your `ant auth login` sign-in or API key (Option B). This repository contains no account, key or token, so downloading it never gives anyone access to someone else's account. **Settings → Status** shows how the app is connected to Claude.

**Your data stays on your computer.** Settings, answers, recordings and usage logs are in `data/`, and any API key is in `.env`. Git ignores both. A new install starts with background preparation off, so the app only uses your Claude account when you start something.

## Requirements

### Supported operating systems

| System | Status |
|---|---|
| **Linux** (Ubuntu 26.04 with GNOME) | Tested. Includes a desktop icon. |
| Other Linux distributions | Should work. Start it with `./run.sh`. |
| **macOS** | Should work, but not tested yet. Start it with `./run.sh` in Terminal. |
| **Windows 10 and 11** | Should work, but not tested yet. Start it with `run.bat`. |

If you try it on macOS or Windows, please tell us how it went (see [Contributing](#contributing)).

### What you need

- **Python 3.11 or newer** (developed on 3.14). On Ubuntu and Debian, also install `python3-venv` (`sudo apt install python3-venv`). On Windows, install Python from python.org.
- **A 64-bit computer with 4 GB of memory** (8 GB recommended). Speech recognition and the Listening voices run on the processor; no graphics card is needed.
- **About 1.5 GB of free disk space**: about 600 MB for the Python packages and 580 MB for the speech models.
- **A current browser**: Chrome, Edge, Firefox or Safari from 2024 or later, and a **microphone** for Speaking.
- **A Claude account of your own**, one of:
  - a Claude Pro or Max plan, with Claude Code 2.1.280 or newer (personal use);
  - a Claude Console account with API credits, signed in with the `ant` CLI or using an API key.

  See [Connect Claude](#connect-claude).
- **An internet connection** to install the app, download the speech models once, and talk to Claude. Everything else runs offline.
- `git`, to clone the repository (or download it as a ZIP).

## Install and start

### Linux and macOS

```bash
git clone https://github.com/hoomanhajrian/celpip-claude-tutor-practice.git  # or download the ZIP and unpack it
cd celpip-claude-tutor-practice
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/download_models.py   # one time: Whisper (~460 MB) + Kokoro (~115 MB)
./run.sh
```

Open **http://127.0.0.1:8000** in your browser. To stop the app, press `Ctrl+C` or close the terminal window.

`./run.sh` creates the virtual environment, installs the dependencies and creates `.env` if they're missing, so after cloning you can also run it directly. Download the models before you start Speaking or Listening.

**Desktop icon (Linux with GNOME):** run `scripts/install_launcher.sh` once. It puts a **CELPIP Claude Tutor Practice** icon on your Desktop and in the app grid. Double-click it to start the app; your browser opens by itself. The app runs in the terminal window that opens, and closing that window stops it. Run the script again if you move the project folder.

### Windows (not tested yet)

In PowerShell:

```powershell
git clone https://github.com/hoomanhajrian/celpip-claude-tutor-practice.git
cd celpip-claude-tutor-practice
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\python scripts\download_models.py
.\run.bat
```

Next time, double-click `run.bat`. Your browser opens after a few seconds. Keep the window open while you practise, and close it to stop the app.

### Then connect Claude

Connect your own Claude account once ([Connect Claude](#connect-claude)). **Settings → Test connection** checks it for free.

Use the app at `http://127.0.0.1:8000`. Browsers only allow the microphone on your own computer's address or over HTTPS, so the Speaking tasks work there.

### Updating

```bash
git pull
```

Then start the app as usual. `run.sh` and `run.bat` install any new dependencies by themselves. Your settings, answers and recordings in `data/` are kept.

## Deploying

This app is designed to run **on each learner's own computer**. To deploy it, install it on the computer of the person who will practise, following the steps above, and have them connect **their own** Claude account.

Don't host it on a server for other people:
- **It has no logins or user accounts.** It accepts connections only from the computer it runs on (see [Privacy](#privacy-and-your-claude-account)).
- **Every request would use your Claude account.** With the Claude Code option that isn't allowed. With the API, you would pay for everyone's usage.

**Moving to another computer or backing up:** stop the app, then copy the `data/` folder. It holds your progress (`celpip.db`), recordings and generated tasks. You can leave out `data/models/` and download it again on the new computer.

## Connect Claude

There are two backends, chosen in **Settings → Backend**.

### Option A: Claude Code on your Claude subscription (personal use only)

If you have a claude.ai plan (Pro, Max, …) and Claude Code installed, the app can run the official `claude` program in headless mode (`claude -p`) for every grading and generation call. Each call:
- has no tools, MCP servers, hooks or saved session;
- uses the same rubric and structured answer format as the API.

Requirements and limits:
- **Setup:** Claude Code 2.1.280 or newer (`claude update`), signed in with your Claude account (run `claude`, then `/login`).
- **Usage limits:** calls count against your plan's usage limits; there is no per-call charge. A Writing grade on Opus 5.5 takes about 40 seconds. If you hit the limit, wait for it to reset or pick Sonnet in Settings.
- **The app stays out of your login:** it never reads or stores your Claude Code login. It removes any `ANTHROPIC_*` key from the call's environment, so a call can't bill an API account by mistake.
- **For you only:** Anthropic allows you to run the unmodified Claude Code program with your own subscription. It does not allow passing other people's requests through it, so don't share or host the app in this mode.
- **CLI path:** if `claude` isn't on your PATH, set `CELPIP_CLAUDE_CLI=/path/to/claude` in `.env`.

### Option B: Claude API (pay-as-you-go credits)

The API is billed separately from a claude.ai subscription, from prepaid credits in the Claude Console. You can sign in (recommended) or use an API key.

**Sign in with the Anthropic CLI.** No key is stored in this project. The CLI keeps short-lived tokens under `~/.config/anthropic/`, they renew themselves, and `ant auth logout` revokes them. Usage is billed to your Claude Console organization, the same as with a key.

1. Install the `ant` CLI. On Linux the [CLI quickstart](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart) gives a one-line download into `/usr/local/bin` (it uses `sudo`). If you have Go, `go install github.com/anthropics/anthropic-cli/v2/cmd/ant@latest` also works.
2. Run `ant auth login` in your own terminal and approve in the browser. This is a Claude Console account, separate from a claude.ai chat subscription.
3. Check it with `ant auth status`. In the app, **Settings → Test connection** confirms it, and the check is free. No restart is needed.

The sign-in lasts a few weeks. When it ends, the app tells you to run `ant auth login` again.

**Or use an API key.** Put `ANTHROPIC_API_KEY=sk-ant-...` in `.env` and restart the app. `.env` is gitignored, but the key never expires on its own, so treat the file like a password.

**Settings → Sign-in** picks which one the app uses:
- *Sign-in first, API key as backup* (default).
- *Sign-in only*: any key in `.env` or your shell is ignored.
- *API key only*.

With a sign-in active, an `ANTHROPIC_API_KEY` exported in your shell can't override it: the app passes the sign-in profile to the SDK explicitly.

## The 30-day plan

The **Plan** page lists 30 days of practice. A practice item is generated by Claude the first time it is needed, which takes 10 seconds to 2 minutes, so there are two ways to get them ready:

- **Prepare now** on any item generates just that one.
- **Prepare the whole month in the background** fills the practice bank while the app is open: one item at a time, in day order, with a short pause between items. Topics rotate through 60 everyday themes so tasks don't repeat. Click the button again to pause.

With the Claude Code backend, background preparation uses your Claude plan's allowance (the same allowance as your Claude chats). When the plan's usage limit is reached, it pauses and tries again later on its own. If you need your allowance for other work, pause it on the Plan page.

**Start a new 30-day plan** (bottom of the Plan page) clears the plan's progress. Your attempts and scores stay in History.

The Guide's samples were written for this app to show what separates each level. They are not official CELPIP samples. Learn the shape of the templates, not the exact words: graders notice memorized phrases that don't fit the task.

## How grading is made precise

1. **Official rubrics.** Writing is scored on Content/Coherence, Vocabulary, Readability and Task Fulfillment. Speaking is scored on Content/Coherence, Vocabulary, Listenability and Task Fulfillment. Each dimension has level descriptors from 3 to 12 (`app/rubrics/*.md`).
2. **Facts come from code, not the AI.** Word count, paragraphs and time used. For Speaking: words per minute, pauses, filler words and time used, all from Whisper word timings.
3. **Structured output.** Claude must quote evidence and explain its reasoning *before* giving each score, and must check every task requirement.
4. **The overall level is computed in code** (rounded mean of the four dimensions). Optional app rules cap Task Fulfillment for answers that are far too short or miss requirements. You can turn the caps off in Settings.
5. **Precise mode** (Settings) grades every answer 3–5 times independently, takes the median per dimension, and flags low confidence when the passes disagree.
6. **Calibration samples** (Settings). Add responses with official scores. The grader uses them as reference examples, and `scripts/calibrate.py` reports the mean error against the official scores.
7. **Checked answer keys.** Generated Reading/Listening sets are checked in code (every evidence quote must appear word for word in the passage). An independent Claude "solver" then answers each question without seeing the key. Questions that fail are repaired once and dropped if they still fail.

**Limits to know:**
- **Speaking pronunciation is judged indirectly.** Claude only sees the transcript plus timing stats and the speech recognizer's per-word confidence; it never hears your audio.
- **Reading/Listening levels are approximate.** They are converted from raw scores using approximate tables, not official ones.

## Cost (rough, Claude Opus 5.5, API backend)

With the Claude Code backend there is no per-call charge; the same work counts against your plan's usage limits instead.

| Action | Approx. cost |
|---|---|
| Grade one Writing/Speaking answer | $0.05–0.15 (precise mode: about 3×) |
| Generate a Writing/Speaking task | ~$0.02 (+ $0.05–0.20 for a Speaking picture) |
| Generate a Reading/Listening set (with key checks) | $0.20–0.50 |

Settings shows your actual token usage and estimated spend. You can switch to a cheaper model there.

## Project layout

```
app/main.py               FastAPI app (binds 127.0.0.1)
app/security.py           keeps the app private: this computer only, no other websites
app/specs.py              official structure, timings and limits
app/rubrics/              rating guides used by the grader
app/llm/claude.py         Claude calls: structured output, caching, refusal fallback, cost log
app/llm/auth.py           picks the API credential: `ant auth login` sign-in or API key
app/llm/claude_code.py    Claude Code backend: headless `claude -p` on your own subscription
app/services/grading.py   grading pipeline (facts → passes → median → caps → overall level)
app/services/generation.py task and test generation + answer-key checks
app/services/speech.py    local Whisper transcription + fluency metrics
app/services/tts.py       local Kokoro voices for Listening
app/services/plan.py      30-day plan + background practice-bank filler
app/content/              Guide: level samples and templates
static/                   front end (plain JS modules, no build step, no CDN)
scripts/                  download_models.py, calibrate.py, install_launcher.sh (Linux desktop icon)
run.sh, run.bat           start the app (Linux/macOS, Windows); launch.sh is the desktop icon's starter
tests/                    pytest suite (Claude is mocked; no API cost)
```

Run the tests with `.venv/bin/python -m pytest -q`.

## Contributing

Help make this app better for everyone preparing for CELPIP. Useful contributions include:
- **Grading feedback:** after your real test, tell us how the app's levels compared with your official scores. This helps most with precision.
- **Wrong answers:** report Reading or Listening questions with a wrong answer key.
- **Guide content:** better sample answers, notes and tips.
- **Code:** testing and fixing the app on Windows and macOS, accessibility, grading improvements backed by calibration results, and better speaking feedback.

Read [CONTRIBUTING.md](CONTRIBUTING.md) before you start. It covers setup, the test suite (no Claude calls, no cost) and the ground rules that keep the app private: it stays on your computer, everyone uses their own Claude account, and no personal data is committed.

Found a security problem? Please report it privately through the repository's **Security** tab instead of opening an issue.

## License

[MIT](LICENSE). You're free to use, change and share this app, including your changes.

The Whisper and Kokoro models that `scripts/download_models.py` fetches have their own licences and aren't part of this repository.

CELPIP is a trademark of Paragon Testing Enterprises, and Claude is a trademark of Anthropic. This is an independent practice tool that uses Claude; it is not affiliated with or endorsed by Paragon or Anthropic. Its levels are estimates, not official scores.
