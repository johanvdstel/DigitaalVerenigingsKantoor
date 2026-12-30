#!/bin/bash
set -eu
cd -- "$(dirname -- "$0")"
python="$HOME/Development/DVK-venv-UNRELEASED/bin/python"
if [[ ! -x "$python" ]]; then
    printf 'De lokale DVK-Pythonomgeving ontbreekt. Voer Install-DVK.command uit.\n' >&2
    exit 1
fi
exec "$python" -I -B "$PWD/dvk_distribution.py" start
