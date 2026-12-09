#!/bin/bash
set -eu
cd -- "$(dirname -- "$0")"
for python in /Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13 /opt/homebrew/bin/python3.13 /usr/local/bin/python3.13; do
    if [[ -x "$python" ]]; then exec "$python" -I -B "$PWD/dvk_distribution.py" install; fi
done
printf 'Python 3.13 ontbreekt. Gebruik de officiële macOS-installer uit de installatiehandleiding.\n' >&2
exit 1
