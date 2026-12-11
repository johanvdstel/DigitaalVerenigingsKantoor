#!/bin/bash
set -eu
umask 077
export PATH=/usr/bin:/bin
cd -- "$(dirname -- "$0")"
home=$(cd -- "$HOME" && pwd -P)
directory="$home/Library/Logs/DVK/Installatie"
current="$home"
for part in Library Logs DVK Installatie; do
    current="$current/$part"
    if [[ -L "$current" || ( -e "$current" && ! -d "$current" ) ]]; then
        printf 'Installatielogboek geblokkeerd door een afwijkende map. Vraag de beheerder om hulp.\n' >&2
        exit 1
    fi
    mkdir -p -- "$current"
done
if [[ ! -O "$directory" || $(stat -f '%Lp' "$directory") != 700 ]]; then
    printf 'Het installatielogboek vereist een besloten logmap van dit account.\n' >&2
    exit 1
fi
log=$(mktemp "$directory/install-$(date -u +%Y%m%dT%H%M%SZ)-XXXXXX")
exec 3>>"$log"
report() {
    printf '%s\n' "$1"
    printf '%s\n' "$1" >&3
}
report 'DVK installer 3 · Python 3.13 zoeken'
printf 'Installatielogboek: %s\n' "$log"
official=/Library/Frameworks/Python.framework/Versions/3.13/bin/python3.13
report "Gecontroleerd officieel Python-pad: $official"
for python in "$official" /opt/homebrew/bin/python3.13 /usr/local/bin/python3.13; do
    if [[ -x "$python" ]] && "$python" -I -B --version >/dev/null 2>&1; then
        exec "$python" -I -B "$PWD/dvk_distribution.py" install "$log"
    fi
done
report 'Python 3.13 ontbreekt of start niet. Installeer de officiële Python en open dit bestand opnieuw.' >&2
exit 1
