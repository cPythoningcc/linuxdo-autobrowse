$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Script = Join-Path $ScriptDir "linuxdo_autobrowse.py"
$env:PYTHONIOENCODING = "utf-8"
$AutoBrowseArgs = @(
    $Script,
    "--visits", "0",
    "--min-pause", "0.9",
    "--max-pause", "2.2",
    "--min-scroll", "800",
    "--max-scroll", "1600",
    "--end-stable-checks", "2",
    "--max-topic-seconds", "420"
)

if ($env:PYTHON) {
    & $env:PYTHON @AutoBrowseArgs
    exit $LASTEXITCODE
}

$CodexPython = Join-Path $HOME ".cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe"
if (Test-Path $CodexPython) {
    & $CodexPython @AutoBrowseArgs
    exit $LASTEXITCODE
}

$Python = Get-Command python -ErrorAction SilentlyContinue
if ($Python -and $Python.Source -notlike "*\Microsoft\WindowsApps\python.exe") {
    & $Python.Source @AutoBrowseArgs
    exit $LASTEXITCODE
}

$PyLauncher = Get-Command py -ErrorAction SilentlyContinue
if ($PyLauncher) {
    & $PyLauncher.Source -3 @AutoBrowseArgs
    exit $LASTEXITCODE
}

throw "Python 3 was not found. Install Python 3.10+ or set the PYTHON environment variable to your python executable."
