param(
    [ValidateSet("fast", "medium", "slow")]
    [string]$Mode,

    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$ExtraArgs = @()
)

$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$Script = Join-Path $ScriptDir "linuxdo_autobrowse.py"
$env:PYTHONIOENCODING = "utf-8"

$Presets = @{
    fast = @(
        "--min-pause", "0.9",
        "--max-pause", "2.2",
        "--min-scroll", "800",
        "--max-scroll", "1600",
        "--end-stable-checks", "2",
        "--max-topic-seconds", "420"
    )
    medium = @(
        "--min-pause", "1.8",
        "--max-pause", "4.0",
        "--min-scroll", "600",
        "--max-scroll", "1200",
        "--end-stable-checks", "3",
        "--max-topic-seconds", "600"
    )
    slow = @(
        "--min-pause", "2.4",
        "--max-pause", "6.5",
        "--min-scroll", "420",
        "--max-scroll", "900",
        "--end-stable-checks", "3",
        "--max-topic-seconds", "900"
    )
}

if (-not $Mode) {
    Write-Host "Choose launch speed:"
    Write-Host "  1) fast   - quickest reading pace"
    Write-Host "  2) medium - balanced reading pace"
    Write-Host "  3) slow   - gentler reading pace"
    $Choice = Read-Host "Enter 1/2/3, or press Enter for medium"

    switch ($Choice) {
        "1" { $Mode = "fast" }
        "2" { $Mode = "medium" }
        "3" { $Mode = "slow" }
        ""  { $Mode = "medium" }
        default { throw "Invalid choice: $Choice. Enter 1, 2, or 3." }
    }
}

Write-Host "Starting mode: $Mode"

$AutoBrowseArgs = @(
    $Script,
    "--visits", "0"
) + $Presets[$Mode] + $ExtraArgs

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
