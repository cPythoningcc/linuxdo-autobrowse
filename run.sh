#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
PYTHON_BIN=${PYTHON:-python3}

PYTHONIOENCODING=utf-8 \
"$PYTHON_BIN" "$SCRIPT_DIR/linuxdo_autobrowse.py" \
  --visits 0 \
  --min-pause 0.9 \
  --max-pause 2.2 \
  --min-scroll 800 \
  --max-scroll 1600 \
  --end-stable-checks 2 \
  --max-topic-seconds 420
