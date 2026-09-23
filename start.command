#!/bin/bash
# Voiceover Studio -- macOS launcher. Double-click me in Finder.
# If macOS says "cannot be opened", run once in Terminal:
#     chmod +x start.command
cd "$(dirname "$0")" || exit 1

echo
echo "  Voiceover Studio"
echo "  ----------------"
echo

PYCMD=""
for c in python3 python; do
  if command -v "$c" >/dev/null 2>&1; then PYCMD="$c"; break; fi
done
if [ -z "$PYCMD" ]; then
  echo "  Python 3 is not installed."
  echo "  Install it from https://www.python.org/downloads/ and try again."
  read -r -p "  Press return to close." _
  exit 1
fi

VPY=".venv/bin/python"
if [ ! -x "$VPY" ]; then
  echo "  First run: setting up. This takes a minute, once."
  "$PYCMD" -m venv .venv || { echo "  Could not create the environment."; read -r _; exit 1; }
fi

if ! "$VPY" -c "import fastapi, uvicorn, edge_tts, multipart" >/dev/null 2>&1; then
  echo "  Installing the bits it needs..."
  "$VPY" -m pip install --upgrade pip --quiet
  "$VPY" -m pip install -r requirements.txt --quiet || {
    echo "  Could not install the required packages. Check you are online."
    read -r _; exit 1; }
fi

if ! command -v ffmpeg >/dev/null 2>&1 && [ ! -x /opt/homebrew/bin/ffmpeg ]; then
  echo
  echo "  NOTE: ffmpeg was not found. Install it with:  brew install ffmpeg"
  echo "  Then close this window and start the app again."
  echo
fi

echo "  Starting... your browser opens by itself."
echo "  The exact address appears just below (usually http://127.0.0.1:8787)."
echo "  Leave this window open. Close it to stop the app."
echo

export VOICEOVER_OPEN=1
"$VPY" app.py

echo
echo "  The app has stopped."
