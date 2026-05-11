#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate

python -m foxboo_signal --version
python -m foxboo-signal --version
foxboo-signal --version
foxboo-signal version
foxboo-signal health --json
