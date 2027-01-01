#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
BLOOD_26="${BLOOD_26:-blood}"
mkdir -p out
export BLOOD_SRC="${BLOOD_SRC:-$PWD/.deps/blood}"
export BLOOD_26="$(command -v "$BLOOD_26")"
bash tools/term/build.sh "$@"
