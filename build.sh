#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
BLOOD_30="${BLOOD_30:-blood}"
mkdir -p out
export BLOOD_SRC="${BLOOD_SRC:-$PWD/.deps/blood}"
export BLOOD_30="$(command -v "$BLOOD_30")"
bash tools/term/build.sh "$@"
