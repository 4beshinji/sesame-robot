#!/usr/bin/env bash
set -euo pipefail
CAD_REPO_ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../../.." && pwd)"
CAD_COMMON_DIR="$(git -C "$CAD_REPO_ROOT" rev-parse --path-format=absolute --git-common-dir)"
export CAD_DATA_DIR="$(dirname -- "$CAD_COMMON_DIR")/.data/cad"
mkdir -p "$CAD_DATA_DIR/tmp"
export TMPDIR="$CAD_DATA_DIR/tmp"
export UV_CACHE_DIR="$CAD_DATA_DIR/cache"
export MPLCONFIGDIR="$CAD_DATA_DIR/matplotlib"
if [[ ! -x "$CAD_DATA_DIR/venv/bin/python" ]]; then
  uv venv --python "${CAD_PYTHON:-3.12}" "$CAD_DATA_DIR/venv"
fi
uv pip install --python "$CAD_DATA_DIR/venv/bin/python" --upgrade \
  -r "$CAD_REPO_ROOT/hardware/cad/tools/requirements.txt"
"$CAD_DATA_DIR/venv/bin/python" "$CAD_REPO_ROOT/hardware/cad/tools/environment.py"
