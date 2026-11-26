#!/bin/bash
# Startet das Cutter Studio (Doppelklick im Finder). Beim ersten Mal ggf.: chmod +x Cutter-Studio-starten.command
cd "$(dirname "$0")"
PY=.venv312/bin/python
[ -x "$PY" ] || PY=python3
exec "$PY" scripts/studio_server.py "$@"
