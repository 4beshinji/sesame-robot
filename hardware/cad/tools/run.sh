#!/usr/bin/env bash
set -euo pipefail
CAD_REPO_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
CAD_COMMON_DIR="$(git -C "$CAD_REPO_ROOT" rev-parse --path-format=absolute --git-common-dir)"
export CAD_DATA_DIR="$(dirname -- "$CAD_COMMON_DIR")/.data/cad"
if [[ ! -x "$CAD_DATA_DIR/venv/bin/python" ]]; then
  echo 'CAD environment is not installed. Run: bash hardware/cad/tools/setup.sh' >&2
  exit 1
fi
export UV_CACHE_DIR="$CAD_DATA_DIR/cache"
export MPLCONFIGDIR="$CAD_DATA_DIR/matplotlib"
mkdir -p "$CAD_DATA_DIR/tmp"
export TMPDIR="$CAD_DATA_DIR/tmp"
exec "$CAD_DATA_DIR/venv/bin/python" "$@"
