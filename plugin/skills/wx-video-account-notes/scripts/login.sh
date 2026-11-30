#!/bin/sh
set -eu
. "$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)/common.sh"

command=${1:-}
case "$command" in start|wait|status|foreground) ;; *) echo "Usage: login.sh start|wait --login-id ID|status|foreground" >&2; exit 2 ;; esac
shift
ensure_uv
[ -x "$uv_command" ] && [ -x "$venv_dir/bin/python" ] || { echo 'Private runtime is not initialized. Run scripts/bootstrap.sh first.' >&2; exit 1; }
export PYTHONPATH="$skill_root"
export UV_PROJECT_ENVIRONMENT="$venv_dir"
exec "$uv_command" run --locked --project "$skill_root" python -X utf8 -m runtime.login "$command" --skill-root "$skill_root" "$@"
