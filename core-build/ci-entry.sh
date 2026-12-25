#!/usr/bin/env bash
set -euo pipefail
if [[ "${ICE_NATIVE_SYNC:-0}" == 1 ]]; then
    exec bash core-build/native-sync.sh "$@"
elif [[ "$1" == package ]]; then
    exec bash core-build/package-deb.sh --dest dist
else
    exec bash core-build/build.sh "$@"
fi
