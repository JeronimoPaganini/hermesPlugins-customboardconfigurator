#!/usr/bin/env bash
#
# Custom Board Configurator — uninstaller for Hermes Agent
# --------------------------------------------------------
# Disables the plugin and removes it from your Hermes plugins directory.
# Your per-board configuration (.board-config.json files) is left untouched.
#
# Usage:
#   ./uninstall.sh                 # remove from ~/.hermes
#   ./uninstall.sh --home /path    # remove from a custom HERMES_HOME
#   HERMES_HOME=/path ./uninstall.sh
#
set -euo pipefail

PLUGIN_NAME="custom-board-configurator"
HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
while [ $# -gt 0 ]; do
  case "$1" in
    --home) HERMES_HOME="$2"; shift 2 ;;
    --home=*) HERMES_HOME="${1#*=}"; shift ;;
    -h|--help) grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

TARGET="$HERMES_HOME/plugins/$PLUGIN_NAME"
echo "==> Uninstalling $PLUGIN_NAME from $HERMES_HOME"

if command -v hermes >/dev/null 2>&1; then
  HERMES_HOME="$HERMES_HOME" hermes plugins disable "$PLUGIN_NAME" 2>/dev/null || true
fi

if [ -d "$TARGET" ]; then
  rm -rf "$TARGET"
  echo "    Removed $TARGET"
else
  echo "    Nothing to remove at $TARGET"
fi

cat <<EOF

✅ Uninstalled: $PLUGIN_NAME

Note: your per-board settings (.board-config.json in each board directory) were
left intact, so re-installing later restores everything. Board working-directory
enforcement is now OFF until a board-config plugin is enabled again.
EOF
