#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
source .venv/bin/activate
streamlit run src/foxboo_signal/dashboard.py --server.headless true
