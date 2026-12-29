# CELPIP AI Tutor Practice

`celpip-ai-tutor-practice` (formerly `celpip-claude-tutor-practice`)

A local practice app for all four sections of CELPIP-General, powered by Claude or Gemini and built around the level you're aiming for: from CLB 4 to 12, chosen when you set up your study plan.

- **Writing**: Task 1 (email, 27 min) and Task 2 (survey, 26 min). Live countdown, word count and drafts saved automatically. The spell checker works like the real test's: misspelled words get a red underline and clicking one shows up to four spellings, but nothing is corrected automatically and grammar, punctuation and capitals aren't checked. American, Canadian and British spellings are all accepted.
- **Speaking**: all 8 tasks plus the practice task, with the official preparation and speaking times. Recording starts automatically after the beep and stops when time runs out. Task 5 includes the choose-then-persuade steps. Tasks 3, 4 and 8 come with a picture: with Gemini, a photo-style picture that Gemini makes; with Claude, the scene described in words.
- **Reading**: Parts 1–4 with the official question counts and timers, inline drop-down blanks, and the Part 2 diagram drawn as a table.
- **Listening**: Parts 1–6. The audio is spoken by local Kokoro voices (a different voice for each speaker) and plays once only. Questions are timed.
- **New tasks on demand**: each section page has a **Generate new … task** button, and the Plan page has one for each of the four sections. Claude or Gemini writes a new task of the type you've practised least, then opens it. To pick the task type yourself, use the cards on the section page.
- **Audio settings**: choose your microphone and speakers, set the volume, and test your microphone with a level meter and playback, in **Settings → Audio** or with the **Microphone & sound** button on each Speaking and Listening test page (just **Sound** on Listening).
- **Timers**: every timed page has **Start**, **Pause** and **Reset**. While a timer is paused, the task is hidden, so pausing can't buy extra time. In Speaking, Pause also pauses the recording, and Reset deletes it and starts over.
- **Notes**: every test page has a **Notes** box, like the paper and pen you get at the test centre. Plan your Writing answer, jot keywords while you prepare to speak, or note names and numbers while you listen. Notes are never graded or sent anywhere: they stay on this computer for that task, so a page reload keeps them, and are deleted when you submit. Like paper, they have no spell check, and pausing the timer hides them along with the task. **Hide** folds the box away on every test page.
- **Study plan**: give your test date and how many full practice tests you want a week, and the app schedules full tests until then. Each test has all 20 scored parts in official order (about 3 hours), runs part after part like the real test, and gives you a level for each section at the end. See [The study plan](#the-study-plan).
- **Guide**: sample answers at levels 5, 7, 9 and 11 for every Writing and Speaking task, with dimension scores, why each sample earns its level and how to reach the next one. Each task also has a template: the structure, a fill-in skeleton and a table showing the same sentence at levels 7, 9 and 11. Reading and Listening get score tables and strategies.
- **Profiles**: several people can practise on one computer. The first page asks who's practising, and each profile has its own progress, study plan, settings and Claude or Google account. Add, edit or delete profiles at any time from the profile menu at the top right. See [Profiles](#profiles-more-than-one-person-on-one-computer).
- **Claude or Gemini**: grading and task generation run on Claude (Claude Code on your subscription, or the Claude API) or on Gemini through Google's Antigravity CLI with your Google account. Pick the backend and model in Settings. See [Connect Claude or Gemini](#connect-claude-or-gemini).
- **Know who graded it, and what to fix first**: every result says which model graded it and through which backend (for example *Claude Sonnet 5.5 through Claude Code*). Mistakes are rated by how much fixing them would raise your score: big effect, some effect, or minor. The big ones come first on each result and in the Mistake bank.
- **Progress**: a dashboard of your level against the target, with trend charts and your weakest dimensions. A **Mistake bank** with rewrite drills and a **History** of every attempt.

**This is a community project, and contributions are welcome**, whether or not you code. See [Contributing](#contributing).

## What runs where

| Part | Runs on |
|---|---|
| Web app, database (SQLite), timers, recording | Your computer |
| Speech-to-text for Speaking (faster-whisper `small.en`) | Your computer (CPU) |
| Listening voices (Kokoro) | Your computer (CPU) |
| Writing spell checker (SCOWL word list) | Your computer |
| Task generation and grading | Claude (`claude-opus-5-5` by default), through Claude Code on your subscription or the Claude API; or Gemini, through the Antigravity CLI on your Google account |

Your recordings and answers stay in `data/`. Only text (task prompts, your written answers, your speech **transcripts**) is sent to Claude, or to Google if you choose Gemini. Audio never leaves your machine.

## Privacy and your AI account

**Only you can open the app.** It listens on your computer only (`127.0.0.1`) and refuses:
- connections from other computers, even on your own network;
- requests from other websites open in your browser, so a web page can't read your answers or start grading on your account;
- other web addresses that point at your computer (a trick called DNS rebinding).

The app has no passwords because nobody else can reach it. [Profiles](#profiles-more-than-one-person-on-one-computer) keep people's practice apart on a shared computer, but they aren't locked. Don't expose it through a proxy or tunnel. The rules are in `app/security.py` and tested in `tests/test_privacy.py`.

**It uses your own Claude or Google account.** Each copy of the app uses the account signed in on the computer it runs on: your Claude Code login (Option A below), your `ant auth login` sign-in or API key (Option B), or your Antigravity login for Gemini (Option C). When several people share the app, each profile signs in with its own account (see [Profiles](#profiles-more-than-one-person-on-one-computer)). This repository contains no account, key or token, so downloading it never gives anyone access to someone else's account. **Settings → Status** shows how the app is connected.

**Your data stays on your computer.** Settings, answers, recordings and usage logs are in `data/`, and any API key is in `.env`. Git ignores both. A new install starts with background preparation off, so the app only uses your account when you start something.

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
- **An AI account of your own**, one of:
  - a Claude Pro or Max plan, with Claude Code 2.1.280 or newer (personal use);
  - a Google account, with Google's Antigravity CLI (`agy`), for Gemini;
  - a Claude Console account with API credits, signed in with the `ant` CLI or using an API key.

  `./install.sh` can install Claude Code or `agy` for you. See [Connect Claude or Gemini](#connect-claude-or-gemini).
- **An internet connection** to install the app, download the speech models once, and talk to Claude or Gemini. Everything else, including speech recognition, the Listening voices and the Writing spell checker, runs offline.
- `git`, to clone the repository (or download it as a ZIP).

## Install and start

### Linux and macOS

```bash
git clone https://github.com/hoomanhajrian/celpip-ai-tutor-practice.git  # or download the ZIP and unpack it
cd celpip-ai-tutor-practice
./install.sh
```

`./install.sh` is a guided setup. It checks each requirement and asks before it installs anything:

1. **Python 3.11 or newer.** If it's missing, it offers to install it with your package manager: `apt`, `dnf`, `pacman` or Homebrew. On Ubuntu and Debian it also installs `python3-venv`.
2. **The app's Python packages**, in a private folder (`.venv`), plus your settings file (`.env`).
3. **The speech models** (about 580 MB, once): Whisper for Speaking, Kokoro voices for Listening.
4. **Your AI account.** It finds Claude Code or Google's Antigravity CLI if they're already installed and signed in. Otherwise you choose one:
   - Claude Code (a Claude Pro or Max plan), installed with the official `curl -fsSL https://claude.ai/install.sh | bash`;
   - Gemini through Google Antigravity (a Google account);
   - the Claude API.

   It then opens the sign-in in your browser. The app also has **Sign in** buttons, so you can skip this step.
5. **A shortcut:** a desktop icon and an app-grid entry on Linux, or a Desktop shortcut on macOS.

Then it starts the app and your browser opens. Run `./install.sh` again any time; it only does what's missing. `./install.sh --yes` accepts every recommended answer.

Next time, double-click the shortcut or run `./run.sh`. The app runs in that terminal window; close it (or press `Ctrl+C`) to stop the app. The first `./run.sh` after cloning runs the setup by itself.

### Windows (not tested yet)

In PowerShell:

```powershell
git clone https://github.com/hoomanhajrian/celpip-ai-tutor-practice.git
cd celpip-ai-tutor-practice
.\run.bat
```

The first start runs the same guided setup (`install.ps1`):
- it offers to install Python with `winget` if it's missing;
- it installs the packages and downloads the speech models;
- it can install and sign in to Claude Code (`irm https://claude.ai/install.ps1 | iex`);
- it adds a Desktop shortcut.

Next time, double-click `run.bat` or the shortcut. Your browser opens after a few seconds. Keep the window open while you practise, and close it to stop the app.

### Manual install

If you'd rather do each step yourself:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python scripts/download_models.py   # one time: Whisper (~460 MB) + Kokoro (~115 MB)
CELPIP_SKIP_SETUP=1 ./run.sh
```

On Linux with GNOME, `scripts/install_launcher.sh` adds the desktop icon.

### In the app

Use the app at `http://127.0.0.1:8000` (or the port you set in `.env`, below). Browsers only allow the microphone on your own computer's address or over HTTPS, so the Speaking tasks work there.

If something is still missing, the app says so and offers a button:
- **Download the speech models** on the dashboard and the Speaking and Listening pages;
- **Sign in with Claude** or **Sign in with Google** in **Settings → Status** and in the warning on each section page.

**Settings → Test connection** checks the AI connection without using your allowance. See [Connect Claude or Gemini](#connect-claude-or-gemini) for the options.

### The settings file (`.env`)

Most settings are on the app's **Settings** page, and each profile has its own. A few things the app needs before anyone signs in live in `.env`, which the setup copies from [`.env.example`](.env.example). Each option there is commented out with an example: remove the `# `, then restart the app.

| Setting | Example | What it does |
|---|---|---|
| `CELPIP_DEFAULT_BACKEND` | `claude_code` | The AI a new profile starts with: `claude_code`, `antigravity` (Gemini) or `api`. `./install.sh` sets it. |
| `ANTHROPIC_API_KEY` | `sk-ant-...` | A Claude API key, if you'd rather not use `ant auth login`. Keep the file private. |
| `ANTHROPIC_PROFILE` | `work` | Use a named `ant` sign-in instead of the active one (for the profile with this computer's sign-ins). |
| `CELPIP_CLAUDE_CLI` | `/home/you/.local/bin/claude` | Where Claude Code is, if it isn't on your PATH. |
| `CELPIP_AGY_CLI` | `/home/you/.local/bin/agy` | Where the Antigravity CLI is, if it isn't on your PATH or in `~/.local/bin`. |
| `CELPIP_PORT` | `8001` | Another port, if 8000 is taken. The app still only listens on this computer. |
| `CELPIP_DISABLE_FILLER` | `1` | Turns off background preparation for every profile. |

`.env` is gitignored and `git pull` never changes it, so after an update, compare it with `.env.example` for new options.

### Updating

```bash
git pull
```

Then start the app as usual. `run.sh` and `run.bat` install any new dependencies by themselves. Your settings, answers and recordings in `data/` are kept.

## Deploying

This app is designed to run **on each learner's own computer**. To deploy it, install it on the computer of the person who will practise, following the steps above, and have them connect **their own** Claude or Google account.

Don't host it on a server for other people:
- **It has no logins.** Profiles are for people who share one computer, not user accounts. The app accepts connections only from the computer it runs on (see [Privacy](#privacy-and-your-ai-account)).
- **Every request would use your account.** With Claude Code or Gemini through Antigravity that isn't allowed. With the API, you would pay for everyone's usage.

**Moving to another computer or backing up:** stop the app, then copy the `data/` folder. It holds every profile's progress, recordings and generated tasks. You can leave out `data/models/` and download it again on the new computer.

## Connect Claude or Gemini

There are three backends, chosen in **Settings → Backend**: two for Claude and one for Gemini.

### Option A: Claude Code on your Claude subscription (personal use only)

If you have a claude.ai plan (Pro, Max, …) and Claude Code installed, the app can run the official `claude` program in headless mode (`claude -p`) for every grading and generation call. Each call:
- has no tools, MCP servers, hooks or saved session;
- uses the same rubric and structured answer format as the API.

Requirements and limits:
- **Setup:** Claude Code 2.1.280 or newer (`claude update`), signed in with your Claude account (run `claude`, then `/login`).
- **Usage limits:** calls count against your plan's usage limits; there is no per-call charge. A Writing grade on Opus 5.5 takes about 40 seconds. If you hit the limit, wait for it to reset or pick Sonnet in Settings.
- **The app stays out of your login:** it never reads or stores your Claude Code login. It removes any `ANTHROPIC_*` key from the call's environment, so a call can't bill an API account by mistake.
- **For you only:** Anthropic allows you to run the unmodified Claude Code program with your own subscription. It does not allow passing other people's requests through it, so don't host the app in this mode. If others practise on your computer, each one gets a profile signed in to their own Claude account (see [Profiles](#profiles-more-than-one-person-on-one-computer)).
- **CLI path:** if `claude` isn't on your PATH, set `CELPIP_CLAUDE_CLI=/path/to/claude` in `.env`.

### Option B: Claude API (pay-as-you-go credits)

The API is billed separately from a claude.ai subscription, from prepaid credits in the Claude Console. You can sign in (recommended) or use an API key.

**Sign in with the Anthropic CLI.** No key is stored in this project. The CLI keeps short-lived tokens under `~/.config/anthropic/`, they renew themselves, and `ant auth logout` revokes them. Usage is billed to your Claude Console organization, the same as with a key.

1. Install the `ant` CLI. On Linux the [CLI quickstart](https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart) gives a one-line download into `/usr/local/bin` (it uses `sudo`). If you have Go, `go install github.com/anthropics/anthropic-cli/v2/cmd/ant@latest` also works.
2. Run `ant auth login` in your own terminal and approve in the browser. This is a Claude Console account, separate from a claude.ai chat subscription. If you also use Claude Code and it warns that its own `/login` is expiring or has ended, run `/login` there first: otherwise Claude Code can switch to this sign-in without asking, which sends its conversation to your Console organization and bills it.
3. Check it with `ant auth status`. In the app, **Settings → Test connection** confirms it, and the check is free. No restart is needed.

The sign-in lasts a few weeks. When it ends, the app tells you to run `ant auth login` again.

**Or use an API key.** Put `ANTHROPIC_API_KEY=sk-ant-...` in `.env` and restart the app. `.env` is gitignored, but the key never expires on its own, so treat the file like a password.

**Settings → API sign-in** picks which one the app uses:
- *Sign-in first, API key as backup* (default).
- *Sign-in only*: any key in `.env` or your shell is ignored.
- *API key only*.

With a sign-in active, an `ANTHROPIC_API_KEY` exported in your shell can't override it: the app passes the sign-in profile to the SDK explicitly.

### Option C: Gemini through Google Antigravity (your Google account)

The app can also use Gemini through Google's official Antigravity CLI (`agy`), signed in with your Google account (Free, Google AI Plus, Pro or Ultra). No Google API key and no billing account. Like Claude Code, it runs the unmodified CLI in headless mode (`agy -p`) and never touches its sign-in.

1. Install the CLI (the Antigravity desktop app doesn't include it): `curl -fsSL https://antigravity.google/cli/install.sh | bash`. It installs to `~/.local/bin/agy`, adds that folder to your PATH, and updates itself in the background.
2. Run `agy login` in your own terminal and sign in with your Google account (skip this if you already signed in to the Antigravity desktop app: they share the sign-in). `agy login --status` checks it.
3. In **Settings → Backend**, choose *Gemini through Google Antigravity*, save, then press **Test connection**. **Gemini model** lists the models your plan includes (from `agy models`); free accounts get fewer of them.

Before you choose it:
- **Google may use what you send.** Under Google's [Antigravity terms](https://antigravity.google/terms/), Google uses prompts and answers (your essays and speech transcripts) to improve its products and models, and people at Google may review them, unless you turn that off with the Enable Telemetry setting in Antigravity.
- **Each person uses their own Google account.** Google's terms allow running the CLI in headless mode from another program, but not sharing one person's plan between several people. The profile that uses this computer's own sign-ins uses the normal `agy` login. Every other profile signs in with its own Google account: press **Sign in with Google** in **Settings → Status**. The login is kept in the profile's own folder (`data/profiles/<id>/antigravity/`) instead of the system keyring. (**Settings → Status** also shows a terminal command that does the same.) Two profiles on the same Google account are refused. Separate logins work on Linux; on macOS and Windows `agy` always uses the system keychain, so there only the computer's own profile can choose Gemini.
- **Locked down.** Every call denies all of the CLI's tools (shell commands, file reads and writes, web, MCP), runs from an empty folder (`~/.cache/celpip-ai-tutor-practice/antigravity`) and drops `GEMINI_API_KEY` and Google Cloud settings from its environment, so it always runs on your Google plan. Afterwards the app deletes the call's conversation from `agy`'s local history (`agy conversations clean`), and its folder of files, so your essays don't pile up there.
- **Pictures for Speaking.** For Speaking Tasks 3, 4 and 8, Gemini makes a photo-style picture of the scene with Antigravity's image tool (about 45 seconds each, from your plan's quota). Those calls may use the image tool; shell commands, file writes, web access and MCP tools stay denied. The app copies the picture into the profile's folder and removes Antigravity's copy. Turn it off in **Settings → Pictures for Speaking Tasks 3, 4 and 8** to have the scene described in words, as it always is with Claude.
- **Usage limits:** calls count against your plan's Antigravity quota, which refreshes weekly (free) or every few hours (Pro and Ultra). When it runs out, the app says so; background preparation waits and tries again later.
- **CLI path:** if `agy` isn't on your PATH or in `~/.local/bin`, set `CELPIP_AGY_CLI=/path/to/agy` in `.env`.

## Profiles: more than one person on one computer

The first page asks **Who's practising?** Pick your profile, or add one. Each profile has its own answers, scores, recordings, study plan, Mistake bank and settings.

- **Switch:** click your name at the top right and pick another profile from the menu.
- **Add, edit or delete:** the same menu has **Add a profile** and **Manage profiles**. On **Manage profiles** you can change a profile's name and colour, move this computer's Claude and Google sign-ins to it, or delete it. Deleting a profile deletes its practice for good. **Settings** also links there.
- **Upgrading:** an install from before profiles becomes one profile, "My profile", with all its practice. You can rename it.

**Each person uses their own Claude or Google account.** Claude Code on a subscription and Antigravity on a Google plan are for their owner only, and on the API, whoever owns the account pays. So:

- **One profile can use the Claude and Google sign-ins already set up on the computer**, usually the person who installed the app. Tick that box when you create it; "My profile" from an upgrade has it already. To give them to another profile (for example, the one with your own name), use **Edit** on **Manage profiles**.
- **Every other profile connects its own account with one button.** With Claude Code or Gemini chosen, **Settings → Status** (and the warning on each section page) has **Sign in with Claude** or **Sign in with Google**. The app starts the official CLI's own sign-in for that profile and opens the sign-in page in a new tab. Sign in there with your own account; the CLI saves the login in the profile's folder, and the app notices when you're done. The app never sees your password or any code or token.
- **Your own second profile?** If the warning shows up in a profile that is yours, and the computer's sign-ins are also yours, press **This is me: use this computer's sign-ins here** instead. It moves them from the other profile (which then needs its own sign-in).
- **Or use a terminal.** **Settings → Status** also shows the command for that profile:
  - Claude Code: `CLAUDE_CONFIG_DIR="…/data/profiles/<id>/claude-code" claude`, then type `/login` and sign in with your own Claude account. This login is kept in the profile's folder, apart from the computer's own Claude Code login. On Windows the command starts with `$env:CLAUDE_CONFIG_DIR=…`, so run it in a new PowerShell window.
  - Claude API: `ant --profile celpip-<id> auth login`. It's a named sign-in kept by `ant`, apart from the computer's own.
  - Gemini (Linux): `DBUS_SESSION_BUS_ADDRESS=… HOME="…/data/profiles/<id>/antigravity" agy login --no-browser`. See [Option C](#option-c-gemini-through-google-antigravity-your-google-account).
- **New profiles start on Sign-in only**, so they never use an API key from `.env`, which belongs to whoever put it there. If the key is yours, choose it in **Settings → API sign-in**.
- **One account, one profile.** If a profile's Claude Code or Antigravity is signed in to the same account as another profile's, the app refuses to use it and says so. The account is compared while checking and never stored or shown.

Good to know:

- **Profiles aren't locked.** Anyone who uses the computer can open any profile. For private data, each person needs their own account on the computer.
- **One profile per browser at a time.** If you switch profiles in one tab, other open tabs ask you to reload, so nothing is saved to the wrong profile.
- **Background preparation** (Plan page) works for the profile that used the app most recently.
- **Where the data is:** `data/profiles.json` lists the profiles, and each one's data is in `data/profiles/<id>/`. An upgraded "My profile" keeps its data where it was (`data/celpip.db`, `data/audio/`, …). The speech models in `data/models/` are shared.

## The study plan

The first time you open the **Plan** page, it asks three things:

- **When is your CELPIP test?**
- **What level are you aiming for?** CLB 4 to 12, for every skill. Your dashboard, charts and score reports measure you against it. You can change it later here or in **Settings**.
- **How many full practice tests a week?** (1 to 7) The form suggests a pace from your recent scores in each skill, the gap to your target and the weeks left: a rule of thumb, not a prediction.

It then schedules full practice tests from today until your test, spread evenly through each week. A preview shows the dates before you confirm. When there's room, the day before your test is left free.

Each full test is the real test's 20 scored parts in official order: Listening Parts 1–6, Reading Parts 1–4, Writing Tasks 1–2 and Speaking Tasks 1–8. It takes about 3 hours.

Taking a test works like the real one:

1. **Get it ready.** **Start Test N** first writes all 20 parts (usually 5 to 15 minutes), so the test then runs without waiting. The test's page shows the progress. Parts are written three at a time and in test order. Listening takes longest because its audio is made on your computer. You can leave the page while it works. **Start now anyway** starts earlier, and the remaining parts keep being written ahead of you.
2. **Take it.** Each part opens as soon as you submit the one before, and a strip at the top shows where you are. Writing and Speaking are graded in the background while you go on. No scores show between parts or sections. You can stop between parts and continue later, or choose **Leave test mode** to see one part's results straight away.
3. **Get your score report.** After the last part, the test's page shows the scoring progress, then your **score report**: a level for each section (Listening and Reading from your total correct answers, Writing and Speaking from the average of their tasks), how many skills reached your target, and your weakest skill. **Get Test N+1 ready** prepares the next test.

If a part's grading fails (for example, at a usage limit), your answer is kept: **Grade them again** retries it. Grading interrupted by closing the app is retried automatically. A Speaking answer with no speech in it shows **Record again**.

**Change or cancel your plan** with the buttons at the bottom of the plan's top card:
- **Change plan** opens the set-up form with your current answers. Change the target, test date or tests a week, and **Replace my plan** makes a new schedule. Parts you've taken stay in History, and parts already prepared but not taken are reused.
- **Cancel plan** removes the schedule (after asking), stops background preparation and brings back the set-up form. Every answer keeps its result in History, and parts already written are kept for your next plan. Only the score reports of finished full tests go away, because they belong to the plan.

**Keep the next 2 tests ready** prepares parts in the background whenever the app is open: one at a time, in test order, with a short pause between them. Topics rotate through 60 everyday themes so tasks don't repeat. Click the button again to pause.

With the Claude Code backend, background preparation uses your Claude plan's allowance (the same allowance as your Claude chats). Each full test needs about 20 generations plus 10 gradings. When the plan's usage limit is reached, preparation pauses and tries again later on its own. If you need your allowance for other work, pause it on the Plan page.

The Guide's samples were written for this app to show what separates each level. They are not official CELPIP samples. Learn the shape of the templates, not the exact words: graders notice memorized phrases that don't fit the task.

## How grading is made precise

1. **Official rubrics.** Writing is scored on Content/Coherence, Vocabulary, Readability and Task Fulfillment. Speaking is scored on Content/Coherence, Vocabulary, Listenability and Task Fulfillment. Each dimension has level descriptors from 3 to 12 (`app/rubrics/*.md`).
2. **Facts come from code, not the AI.** Word count, paragraphs and time used. For Speaking: words per minute, pauses, filler words and time used, all from Whisper word timings.
3. **Structured output.** The grader (Claude or Gemini) must quote evidence and explain its reasoning *before* giving each score, and must check every task requirement. Every result shows which model graded it.
4. **The overall level is computed in code** (rounded mean of the four dimensions). Optional app rules cap Task Fulfillment for answers that are far too short or miss requirements. You can turn the caps off in Settings.
5. **Precise mode** (Settings) grades every answer 3–5 times independently, takes the median per dimension, and flags low confidence when the passes disagree.
6. **Calibration samples** (Settings). Add responses with official scores. The grader uses them as reference examples, and `scripts/calibrate.py` reports the mean error against the official scores.
7. **Checked answer keys.** Generated Reading/Listening sets are checked in code (every evidence quote must appear word for word in the passage). An independent "solver" call then answers each question without seeing the key. Questions that fail are repaired once and dropped if they still fail.

**Limits to know:**
- **Speaking pronunciation is judged indirectly.** The grader only sees the transcript plus timing stats and the speech recognizer's per-word confidence; it never hears your audio.
- **Reading/Listening levels are approximate.** They are converted from raw scores using approximate tables, not official ones.
- **Spelling still counts.** As on the real test, the spell checker only flags words; a misspelling you leave in your answer is marked down under Readability.

## Cost (rough, Claude Opus 5.5, API backend)

With Claude Code or Gemini through Antigravity there is no per-call charge; the same work counts against your plan's usage limits instead.

| Action | Approx. cost |
|---|---|
| Grade one Writing/Speaking answer | $0.05–0.15 (precise mode: about 3×) |
| Generate a Writing/Speaking task | ~$0.02 (Speaking pictures are made only with Gemini, from your Google plan) |
| Generate a Reading/Listening set (with key checks) | $0.20–0.50 |

Settings shows your actual token usage and estimated spend. You can switch to a cheaper model there.

## Project layout

```
app/main.py               FastAPI app (binds 127.0.0.1); picks the profile for each request
app/services/signin.py    "Sign in with Claude / Google": runs the CLI's own browser sign-in for a profile
app/services/models_setup.py  downloads the speech models (from the app or scripts/download_models.py)
app/profiles.py           profiles: one data folder and its own Claude or Google sign-in per person
app/security.py           keeps the app private: this computer only, no other websites
app/specs.py              official structure, timings and limits
app/rubrics/              rating guides used by the grader
app/llm/claude.py         Claude calls: structured output, caching, refusal fallback, cost log
app/llm/auth.py           picks the API credential: `ant auth login` sign-in or API key
app/llm/claude_code.py    Claude Code backend: headless `claude -p` on your own subscription
app/llm/antigravity.py    Gemini backend: headless `agy -p` (Google Antigravity CLI) on your own Google account
app/services/grading.py   grading pipeline (facts → passes → median → caps → overall level)
app/services/generation.py task and test generation + answer-key checks
app/services/speech.py    local Whisper transcription + fluency metrics
app/services/tts.py       local Kokoro voices for Listening
app/services/spelling.py  Writing spell checker, as strong as the real test's (word list in app/content/spelling/)
app/services/plan.py      study plan (full tests to your test date) + background practice-bank filler
app/content/              Guide: level samples and templates; spelling/: the spell checker's word list
static/                   front end (plain JS modules, no build step, no CDN)
scripts/                  download_models.py, calibrate.py, install_launcher.sh (Linux desktop icon),
                          build_spelling_words.py (rebuilds the spell checker's word list)
install.sh, install.ps1   guided setup (Linux/macOS, Windows): checks and installs what the app needs
run.sh, run.bat           start the app (Linux/macOS, Windows); launch.sh is the desktop icon's starter
tests/                    pytest suite (the AI is mocked; no cost); tests/js: front-end tests run with Node.js
```

Run the tests with `.venv/bin/python -m pytest -q`.

## Contributing

Help make this app better for everyone preparing for CELPIP. Useful contributions include:
- **Grading feedback:** after your real test, tell us how the app's levels compared with your official scores. This helps most with precision.
- **Wrong answers:** report Reading or Listening questions with a wrong answer key.
- **Guide content:** better sample answers, notes and tips.
- **Code:** testing and fixing the app on Windows and macOS, accessibility, grading improvements backed by calibration results, and better speaking feedback.
- **Real-test details:** if something here works differently from your real CELPIP test (timers, the spell checker, how audio plays), tell us so we can match it.

Read [CONTRIBUTING.md](CONTRIBUTING.md) before you start. It covers setup, the test suite (no Claude calls, no cost) and the ground rules that keep the app private: it stays on your computer, everyone uses their own Claude or Google account, and no personal data is committed.

Found a security problem? Please report it privately through the repository's **Security** tab instead of opening an issue.

## License

[MIT](LICENSE). You're free to use, change and share this app, including your changes.

The Whisper and Kokoro models that `scripts/download_models.py` fetches have their own licences and aren't part of this repository.

The spell checker's word list (`app/content/spelling/`) comes from [SCOWL](https://wordlist.aspell.net) by Kevin Atkinson and others, under its own permissive licence: see [app/content/spelling/COPYRIGHT](app/content/spelling/COPYRIGHT).

CELPIP is a trademark of Paragon Testing Enterprises, Claude is a trademark of Anthropic, and Gemini and Antigravity are trademarks of Google. This is an independent practice tool that uses Claude or Gemini; it is not affiliated with or endorsed by Paragon, Anthropic or Google. Its levels are estimates, not official scores.
