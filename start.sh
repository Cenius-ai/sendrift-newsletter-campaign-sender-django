#!/usr/bin/env bash
# Start Sendrift in the foreground on 0.0.0.0:$PORT (default 8000).
set -euo pipefail
cd "$(dirname "$0")"

PORT="${PORT:-8000}"
echo "Sendrift: listening on 0.0.0.0:${PORT}"
exec "${PYTHON_BIN:-python3}" manage.py runserver "0.0.0.0:${PORT}"
