# Security Policy

## Local Data

This tool stores local runtime state:

- Chrome profile data in `.chrome-profile/`
- Per-account visited-topic databases in `account_databases/`
- Optional run logs

Do not publish these files. They may contain account identifiers, browsing history, or browser session state.

## Credentials

The tool does not ask for, store, or print passwords. Login is completed manually in the visible browser window.

## Reporting Issues

Please do not include private logs, cookies, browser profile files, or database contents in public issues. Redact account names and topic URLs if needed.
