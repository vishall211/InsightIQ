#!/usr/bin/env bash

set -euo pipefail
cd "$(dirname "$0")"

uv_command=uv
if ! command -v uv >/dev/null 2>&1 && [[ -x .tools/uv ]]; then
  uv_command=.tools/uv
fi

run_tool() {
  local tool="$1"
  shift
  if [[ -x ".venv/bin/$tool" ]]; then
    ".venv/bin/$tool" "$@"
  elif command -v "$uv_command" >/dev/null 2>&1; then
    "$uv_command" run --locked --extra dev "$tool" "$@"
  else
    printf 'No project environment found. Install uv, then choose environment setup.\n' >&2
    return 1
  fi
}

while true; do
  cat <<'MENU'

InsightIQ launcher
1) Launch GUI
2) Run tests
3) Run lint checks
4) Check formatting
5) Set up or update environment
0) Exit
MENU
  read -r -p "Choose an option: " choice

  case "$choice" in
    1) run_tool streamlit run src/insightiq/app.py ;;
    2) run_tool pytest ;;
    3) run_tool ruff check . ;;
    4) run_tool ruff format --check . ;;
    5)
      if command -v "$uv_command" >/dev/null 2>&1; then
        "$uv_command" sync --locked --extra dev
      else
        printf 'Install uv first: https://docs.astral.sh/uv/getting-started/installation/\n' >&2
        exit 1
      fi
      ;;
    0) exit 0 ;;
    *) printf 'Invalid option. Enter 0, 1, 2, 3, 4, or 5.\n' ;;
  esac
done
