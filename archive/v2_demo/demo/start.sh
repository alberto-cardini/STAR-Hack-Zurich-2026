#!/bin/sh
# CST jury demo: one command, works offline. Opens http://localhost:8503
cd "$(dirname "$0")/../../.." || exit 1
exec .venv/bin/streamlit run archive/v2_demo/demo/app.py --server.port 8503 --server.headless true \
  --browser.gatherUsageStats false --theme.base light --theme.primaryColor "#257de0"
