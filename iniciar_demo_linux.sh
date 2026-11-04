#!/usr/bin/env sh
set -eu
cd "$(dirname "$0")"
exec python3 app_zmvm_anual/server.py --demo --open
