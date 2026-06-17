#!/usr/bin/env bash
set -e
cd "$(dirname "$0")"

echo "=============================================="
echo "Grand Content Hub V3 - Web App Launcher"
echo "=============================================="

if ! command -v python3 >/dev/null 2>&1; then
  echo "Python 3 was not found. Install Python 3.11+ first."
  exit 1
fi

if [ ! -d .venv ]; then
  python3 -m venv .venv
fi

. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt

( sleep 2; python - <<'PY'
import webbrowser
webbrowser.open('http://localhost:8501')
PY
) &

python -m streamlit run app.py --server.port 8501 --server.address 127.0.0.1
