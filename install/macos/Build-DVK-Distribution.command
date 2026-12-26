#!/bin/bash
set -eu
cd -- "$(dirname -- "$0")"
for python in /Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13 /opt/homebrew/bin/python3.13 /usr/local/bin/python3.13; do
    if [[ -x "$python" ]]; then exec "$python" -I -B "$PWD/dvk_distribution.py" build; fi
done
printf 'Installeer eerst Python 3.13 volgens de distributiehandleiding.\n' >&2
exit 1
