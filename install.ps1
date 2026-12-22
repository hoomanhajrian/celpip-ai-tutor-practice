# Guided setup for CELPIP AI Tutor Practice on Windows (not tested yet: please report problems).
# Checks what the app needs, offers to install what's missing (asking first), and can start the app.
# Safe to run again: it only does what isn't done yet. run.bat runs it on the first start.
#
#   powershell -ExecutionPolicy Bypass -File install.ps1          ask before each step
#   powershell -ExecutionPolicy Bypass -File install.ps1 -Yes     accept the recommended answers
param([switch]$Yes, [switch]$NoStart)

Set-Location -LiteralPath $PSScriptRoot

function Step($t) { Write-Host ""; Write-Host "== $t ==" -ForegroundColor Cyan }
function Ok($t) { Write-Host "  OK  $t" -ForegroundColor Green }
function Warn($t) { Write-Host "  !   $t" -ForegroundColor Yellow }
function Note($t) { Write-Host "      $t" -ForegroundColor DarkGray }
function Ask($q, $def = 'Y') {
  if ($Yes) { return $def -eq 'Y' }
  $hint = if ($def -eq 'Y') { '[Y/n]' } else { '[y/N]' }
  $a = Read-Host "  $q $hint"
  if (-not $a) { $a = $def }
  return $a -match '^[Yy]'
}
function Has($name) { return [bool](Get-Command $name -ErrorAction SilentlyContinue) }

# A Python 3.11+ command, as an array (e.g. @('py', '-3')), or $null.
function Find-Python {
  foreach ($cand in @(@('py', '-3'), @('python'), @('python3'))) {
    if (-not (Has $cand[0])) { continue }
    $args_ = @($cand | Select-Object -Skip 1) + @('-c', 'import sys; sys.exit(0 if sys.version_info >= (3, 11) else 1)')
    & $cand[0] @args_ 2>$null
    if ($LASTEXITCODE -eq 0) { return , $cand }
  }
  return $null
}

Write-Host "CELPIP AI Tutor Practice: setup" -ForegroundColor White
Note "Everything runs on this computer except the AI, which uses your own Claude or Google account."

# ---------------------------------------------------------------- Python
Step "1. Python 3.11 or newer"
$py = Find-Python
if (-not $py -and -not (Test-Path '.venv\Scripts\python.exe')) {
  Warn "Python 3.11 or newer isn't installed."
  if ((Has 'winget') -and (Ask "Install Python 3.13 with winget now?")) {
    winget install -e --id Python.Python.3.13 --accept-source-agreements --accept-package-agreements
    Warn "Python was installed. Close this window and start run.bat again, so Windows finds it."
    Read-Host "  Press Enter to close"
    exit 1
  }
  Warn "Install Python 3.11 or newer from https://www.python.org/downloads/ (tick 'Add python.exe to PATH'), then start run.bat again."
  exit 1
}
if ($py) { $v = & $py[0] @(@($py | Select-Object -Skip 1) + @('--version')); Ok "$v" }

# ---------------------------------------------------------------- packages
Step "2. The app's Python packages"
if (-not (Test-Path '.venv\Scripts\python.exe')) {
  & $py[0] @(@($py | Select-Object -Skip 1) + @('-m', 'venv', '.venv'))
  if (-not (Test-Path '.venv\Scripts\python.exe')) { Warn "Couldn't create the virtual environment."; exit 1 }
  & .venv\Scripts\python.exe -m pip install -q --upgrade pip
  Ok "Virtual environment created (.venv)"
}
$installed = (Test-Path '.venv\installed-requirements.txt') -and ((Get-FileHash requirements.txt).Hash -eq (Get-FileHash '.venv\installed-requirements.txt').Hash)
if ($installed) { Ok "Packages already installed" } else {
  Write-Host "  Installing packages (about 600 MB the first time, a few minutes)..."
  & .venv\Scripts\python.exe -m pip install -r requirements.txt
  if ($LASTEXITCODE -ne 0) { Warn "Couldn't install the packages. Check your internet connection and try again."; exit 1 }
  Copy-Item requirements.txt '.venv\installed-requirements.txt' -Force
  Ok "Packages installed"
}
if (-not (Test-Path '.env')) { Copy-Item '.env.example' '.env'; Ok "Created .env (your settings file; keep it private)" }

# ---------------------------------------------------------------- speech models
Step "3. Speech models (for Speaking and Listening)"
$whisper = Get-ChildItem 'data\models\whisper' -Directory -Filter 'models--*' -ErrorAction SilentlyContinue
if ($whisper -and (Test-Path 'data\models\kokoro\kokoro-v1.0.int8.onnx') -and (Test-Path 'data\models\kokoro\voices-v1.0.bin')) {
  Ok "Already downloaded"
} else {
  Note "Whisper turns your spoken answers into text and Kokoro reads Listening aloud, both on this computer."
  if (Ask "Download them now (about 580 MB, one time)?") {
    & .venv\Scripts\python.exe scripts\download_models.py
    if ($LASTEXITCODE -eq 0) { Ok "Speech models ready" } else { Warn "The download didn't finish. The app shows a Download button to retry." }
  } else { Warn "Skipped. The app shows a Download button when you're ready." }
}

# ---------------------------------------------------------------- AI account
Step "4. Your AI account (grades your answers and writes new tasks)"
function Set-DefaultBackend($value, $label) {
  $lines = @(Get-Content '.env' -ErrorAction SilentlyContinue | Where-Object { $_ -notmatch '^CELPIP_DEFAULT_BACKEND=' })
  $lines += "CELPIP_DEFAULT_BACKEND=$value"
  Set-Content '.env' $lines
  Ok "New profiles will start with: $label (each profile can change it in Settings)"
}
function Claude-SignedIn { if (-not (Has 'claude')) { return $false }; $s = (claude auth status 2>$null) -join ''; return $s -match '"loggedIn":\s*true' }

if (Claude-SignedIn) {
  Ok "Claude Code is installed and signed in"
  if (-not (Select-String -Path '.env' -Pattern '^CELPIP_DEFAULT_BACKEND=' -Quiet)) { Set-DefaultBackend 'claude_code' 'Claude Code' }
} else {
  Write-Host "  Which should the app use? You can change it any time in Settings."
  Write-Host "    1) Claude Code with a Claude Pro or Max plan (recommended)"
  Write-Host "    2) Claude API with Claude Console credits (pay per use)"
  Write-Host "    3) Not now"
  Note "(Gemini through Google Antigravity also works on Windows, for this computer's own profile: see the README.)"
  $choice = if ($Yes) { '1' } else { Read-Host "  Your choice [1]" }
  if (-not $choice) { $choice = '1' }
  switch ($choice) {
    '1' {
      if (-not (Has 'claude') -and (Ask "Install Claude Code now (irm https://claude.ai/install.ps1 | iex)?")) {
        Invoke-RestMethod https://claude.ai/install.ps1 | Invoke-Expression
        $env:Path = "$env:USERPROFILE\.local\bin;$env:Path"
      }
      if ((Has 'claude') -and -not (Claude-SignedIn) -and (Ask "Sign in to Claude now? Your browser opens; sign in with your own Claude account.")) {
        claude auth login --claudeai
      }
      if (Claude-SignedIn) { Ok "Claude Code is signed in" } else { Warn "Not signed in yet: the app has a Sign in with Claude button (Settings)." }
      Set-DefaultBackend 'claude_code' 'Claude Code'
    }
    '2' {
      Note "Install the ant CLI (https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart),"
      Note "then run: ant auth login   (or put ANTHROPIC_API_KEY=... in .env)."
      Set-DefaultBackend 'api' 'the Claude API'
    }
    default { Note "Skipped. The app shows Sign in buttons in Settings when you're ready." }
  }
}

# ---------------------------------------------------------------- shortcut
Step "5. A shortcut to start the app"
$desktop = [Environment]::GetFolderPath('Desktop')
$lnk = Join-Path $desktop 'CELPIP AI Tutor Practice.lnk'
if (Test-Path $lnk) { Ok "Desktop shortcut already there" }
elseif (Ask "Add a shortcut to your Desktop (double-click it to start the app)?") {
  $shell = New-Object -ComObject WScript.Shell
  $s = $shell.CreateShortcut($lnk)
  $s.TargetPath = Join-Path $PSScriptRoot 'run.bat'
  $s.WorkingDirectory = $PSScriptRoot
  $s.Save()
  Ok "Desktop shortcut: $lnk"
}

Step "Done"
Ok "Setup is complete. Start the app any time with run.bat (or the shortcut)."
Note "The first page asks who's practising: create your profile there."
if (-not $NoStart -and (Ask "Start the app now? Your browser opens by itself.")) { & (Join-Path $PSScriptRoot 'run.bat') }
exit 0
