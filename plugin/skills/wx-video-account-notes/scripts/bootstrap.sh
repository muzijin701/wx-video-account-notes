#!/bin/sh
set -eu
. "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)/common.sh"

prune_cache=0
if [ "${1:-}" = "--prune-cache" ]; then prune_cache=1; fi
ensure_uv
initialize_python_environment
set -- run --locked --no-python-downloads --project "$skill_root" --link-mode copy "$skill_root/runtime/bootstrap.py" --skill-root "$skill_root" --runtime-root "$runtime_root"
if [ "$prune_cache" -eq 1 ]; then set -- "$@" --prune-cache; fi
"$uv_command" "$@"
echo '[wx-video-account-notes] Bootstrap complete.'
