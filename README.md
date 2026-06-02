# Linux.do Auto Browse

A local, visible Chrome automation tool for gently browsing unread Linux.do topics.

The tool opens a separate Chrome profile, waits until Linux.do is logged in, then keeps reading topics that have not been visited by the current account. Browsed topics are stored in a per-account SQLite database so repeated runs skip previously read topics.

## Features

- Uses only Python standard library; no pip dependencies.
- Opens a visible Chrome or Edge window.
- Waits for Linux.do login before browsing.
- Maintains one SQLite visited-topic database per logged-in account.
- Migrates the legacy `.visited_topics.json` history into the first detected account database.
- Scrolls each topic until the bottom appears stable.
- Supports unlimited browsing with `--visits 0` or a fixed limit with `--visits N`.

## Responsible Use

Use this as a personal reading helper. Do not use it to inflate metrics, bypass site restrictions, evade verification, scrape private content, or create excessive load. You are responsible for complying with Linux.do rules and any applicable terms.

The program intentionally uses a visible browser and does not hide automation, solve CAPTCHAs, read cookies, or collect passwords.

## Requirements

- Windows, macOS, or Linux
- Python 3.10+
- Google Chrome or Microsoft Edge

No third-party Python packages are required.

If Python is not on `PATH`, set the `PYTHON` environment variable to your Python executable before using the helper scripts.

## Quick Start

Windows one-click startup:

1. Double-click `启动自动浏览.cmd`.
2. Choose a reading pace:
   - `1` 快速
   - `2` 中速
   - `3` 慢速

Windows PowerShell:

```powershell
cd path\to\linuxdo-autobrowse
.\run_python_autobrowse.ps1 -Mode fast
.\run_python_autobrowse.ps1 -Mode medium
.\run_python_autobrowse.ps1 -Mode slow
```

macOS/Linux:

```sh
cd path/to/linuxdo-autobrowse
sh ./run.sh fast
sh ./run.sh medium
sh ./run.sh slow
```

The three modes only change reading pace: pause length, scroll distance, bottom stability checks, and per-topic safety time.

Or run Python directly:

```powershell
python .\linuxdo_autobrowse.py --visits 0 --min-pause 0.9 --max-pause 2.2 --min-scroll 800 --max-scroll 1600 --end-stable-checks 2 --max-topic-seconds 420
```

On first run, the browser may open `https://linux.do/login`. Log in manually in that window. Once login is detected, browsing starts automatically.

By default, the script launches its own visible Chrome or Edge instance with the project `.chrome-profile/` directory and chooses a free DevTools port starting at `--port`. It does not reuse arbitrary existing DevTools sessions. To connect to a browser you started manually with remote debugging, use `--attach --port <port>` explicitly.

## Userscript Install Helper

The optional Tampermonkey userscript can be installed from a local helper page:

```powershell
node .\serve-userscript.js
```

Then open `http://127.0.0.1:8765/` and click **Install / Update userscript**.

## Common Options

```powershell
# Browse indefinitely
python .\linuxdo_autobrowse.py --visits 0

# Browse 100 topics then stop
python .\linuxdo_autobrowse.py --visits 100

# Slower, gentler scrolling
python .\linuxdo_autobrowse.py --min-pause 2.5 --max-pause 6.5 --min-scroll 420 --max-scroll 900

# Use a specific Chrome executable
python .\linuxdo_autobrowse.py --chrome-path "C:\Program Files\Google\Chrome\Application\chrome.exe"

# Attach to an existing Chrome DevTools endpoint you started manually
python .\linuxdo_autobrowse.py --attach --port 9222
```

## Data Storage

Runtime files are intentionally local and ignored by git:

- `.chrome-profile/`: separate browser profile and login state
- `account_databases/*.sqlite3`: per-account visited-topic databases
- `.visited_topics.json`: legacy history file, migrated once
- `*.log`: run logs

To let an account revisit old topics, delete that account's SQLite file from `account_databases/`.

## Stop

Press `Ctrl+C` in the terminal running the script.

If it was launched in the background, stop the Python process:

```powershell
Get-Process python
Stop-Process -Id <PID>
```

## License

MIT
