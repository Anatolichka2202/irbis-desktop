#!/bin/sh
set -eu
directory=$(CDPATH='' cd -- "$(dirname -- "$0")" && pwd)
exec /usr/bin/python3 -B "$directory/bin/manage.py" uninstall "$@"
