#!/usr/bin/env bash
# Install or update HearthLedger agent profiles from this checkout into Hermes.
#
#   ./install.sh                    dry run: show what would be installed, change nothing
#   ./install.sh --apply            install/update every profile under profiles/
#   ./install.sh --apply bank-blacksmith
#
# Uses Hermes' own profile distributions (`hermes profile install`). Only the paths each
# profile's distribution.yaml declares are copied. Hermes never copies or replaces a profile's
# .env, memories, sessions, state.db or logs, keeps an edited config.yaml on update, and installs
# new cron jobs PAUSED: resume them yourself with `hermes -p <profile> cron resume <job>`.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
HERMES_DIR="${HERMES_DIR:-$HOME/.hermes}"
APPLY=0
PROFILES=()

for arg in "$@"; do
  case "$arg" in
    --apply) APPLY=1 ;;
    -h|--help) sed -n '2,12p' "$0"; exit 0 ;;
    -*) echo "unknown option: $arg" >&2; exit 1 ;;
    *) PROFILES+=("$arg") ;;
  esac
done
if [ ${#PROFILES[@]} -eq 0 ]; then
  for d in "$ROOT"/profiles/*/; do PROFILES+=("$(basename "$d")"); done
fi

command -v hermes >/dev/null || { echo "hermes is not on PATH" >&2; exit 1; }

for name in "${PROFILES[@]}"; do
  src="$ROOT/profiles/$name"
  [ -f "$src/distribution.yaml" ] || { echo "no distribution.yaml in profiles/$name" >&2; exit 1; }
  if [ -d "$HERMES_DIR/profiles/$name" ]; then
    action="update"; cmd=(hermes profile install "$src" --force --yes)
  else
    action="install"; cmd=(hermes profile install "$src" --yes)
  fi
  echo "== $name ($action)"
  echo "   owned paths:"
  sed -n '/^distribution_owned:/,/^[^ ]/p' "$src/distribution.yaml" | grep -E '^\s+-' | sed 's/^/   /'
  if [ "$APPLY" -eq 1 ]; then
    "${cmd[@]}"
  else
    echo "   would run: ${cmd[*]}"
  fi
done

[ "$APPLY" -eq 1 ] || echo "Dry run. Re-run with --apply to install."
