#!/usr/bin/env sh
set -eu

SCRIPT_DIR=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)
if [ -n "${PYTHON:-}" ]; then
  PYTHON_BIN=$PYTHON
elif command -v python3 >/dev/null 2>&1 && python3 -c 'import sys' >/dev/null 2>&1; then
  PYTHON_BIN=python3
elif command -v python >/dev/null 2>&1; then
  PYTHON_BIN=python
else
  echo "Python 3 was not found. Install Python 3.10+ or set PYTHON=/path/to/python." >&2
  exit 127
fi
MODE=${1:-fast}

case "$MODE" in
  fast)
    shift || true
    MODE_ARGS="--min-pause 0.9 --max-pause 2.2 --min-scroll 800 --max-scroll 1600 --end-stable-checks 2 --max-topic-seconds 420"
    ;;
  medium)
    shift || true
    MODE_ARGS="--min-pause 1.8 --max-pause 4.0 --min-scroll 600 --max-scroll 1200 --end-stable-checks 3 --max-topic-seconds 600"
    ;;
  slow)
    shift || true
    MODE_ARGS="--min-pause 2.4 --max-pause 6.5 --min-scroll 420 --max-scroll 900 --end-stable-checks 3 --max-topic-seconds 900"
    ;;
  *)
    echo "Unknown mode: $MODE" >&2
    echo "Usage: sh ./run.sh [fast|medium|slow] [extra linuxdo_autobrowse.py args...]" >&2
    exit 2
    ;;
esac

echo "Starting mode: $MODE"

# shellcheck disable=SC2086
PYTHONIOENCODING=utf-8 \
"$PYTHON_BIN" "$SCRIPT_DIR/linuxdo_autobrowse.py" \
  --visits 0 \
  $MODE_ARGS \
  "$@"
