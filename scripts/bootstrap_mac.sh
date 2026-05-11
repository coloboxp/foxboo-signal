#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

echo "[1/4] Checking Python runtime"
if ! command -v python3 >/dev/null 2>&1; then
  echo "python3 is required"
  exit 1
fi

python3 - <<'PY'
import sys

if sys.version_info < (3, 11):
    version = ".".join(str(part) for part in sys.version_info[:3])
    raise SystemExit(f"python3 >= 3.11 is required, found {version}")
PY

echo "[2/4] Creating or reusing .venv"
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi

source .venv/bin/activate

echo "[3/4] Updating pip"
python -m pip install --upgrade pip

echo "[4/4] Installing FoxBoo Signal with dev tools and dashboard"
python -m pip install -e ".[dev,dashboard]"

echo "FoxBoo Signal environment created."
echo "Next: copy .env.example to .env and configure only the sources you need."
