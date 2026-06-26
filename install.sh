#!/usr/bin/env bash
#
# Custom Board Configurator — installer for Hermes Agent
# ------------------------------------------------------
# Copies this plugin into your Hermes plugins directory and enables it.
# This plugin supersedes the older "kanban-config" plugin; to avoid two
# plugins registering the same hooks, the installer DISABLES kanban-config.
# Safe to re-run: it performs a clean, idempotent (re)install.
#
# Usage:
#   ./install.sh                 # install into ~/.hermes
#   ./install.sh --home /path    # install into a custom HERMES_HOME
#   HERMES_HOME=/path ./install.sh
#   ./install.sh --no-enable     # copy files but don't touch config.yaml
#   ./install.sh --remove-old    # also delete the old kanban-config plugin dir
#
set -euo pipefail

PLUGIN_NAME="custom-board-configurator"
OLD_PLUGIN="kanban-config"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

HERMES_HOME="${HERMES_HOME:-$HOME/.hermes}"
DO_ENABLE=1
REMOVE_OLD=0
while [ $# -gt 0 ]; do
  case "$1" in
    --home) HERMES_HOME="$2"; shift 2 ;;
    --home=*) HERMES_HOME="${1#*=}"; shift ;;
    --no-enable) DO_ENABLE=0; shift ;;
    --remove-old) REMOVE_OLD=1; shift ;;
    -h|--help) grep '^#' "$0" | sed 's/^# \{0,1\}//'; exit 0 ;;
    *) echo "Unknown argument: $1" >&2; exit 2 ;;
  esac
done

TARGET="$HERMES_HOME/plugins/$PLUGIN_NAME"

echo "==> Custom Board Configurator installer"
echo "    Source : $SCRIPT_DIR"
echo "    Target : $TARGET"

if [ ! -f "$SCRIPT_DIR/plugin.yaml" ]; then
  echo "ERROR: plugin.yaml not found next to install.sh — run this from the plugin repo." >&2
  exit 1
fi

mkdir -p "$HERMES_HOME/plugins"

# ── Copy plugin files (exclude VCS / build / installer cruft) ───────────────
EXCLUDES=( '.git' '__pycache__' '*.pyc' 'install.sh' 'uninstall.sh' '.gitignore' )
echo "==> Copying plugin files..."
if command -v rsync >/dev/null 2>&1; then
  RSYNC_EXCLUDES=()
  for e in "${EXCLUDES[@]}"; do RSYNC_EXCLUDES+=( --exclude "$e" ); done
  mkdir -p "$TARGET"
  rsync -a --delete "${RSYNC_EXCLUDES[@]}" "$SCRIPT_DIR/" "$TARGET/"
else
  TAR_EXCLUDES=()
  for e in "${EXCLUDES[@]}"; do TAR_EXCLUDES+=( --exclude "$e" ); done
  rm -rf "$TARGET"
  mkdir -p "$TARGET"
  ( cd "$SCRIPT_DIR" && tar "${TAR_EXCLUDES[@]}" -cf - . ) | ( cd "$TARGET" && tar -xf - )
fi

# ── Syntax sanity check ─────────────────────────────────────────────────────
if command -v python3 >/dev/null 2>&1; then
  echo "==> Validating Python sources..."
  python3 - "$TARGET" <<'PY'
import ast, pathlib, sys
root = pathlib.Path(sys.argv[1])
ok = True
for p in root.rglob("*.py"):
    try:
        ast.parse(p.read_text(encoding="utf-8"))
    except SyntaxError as e:
        ok = False
        print(f"    SYNTAX ERROR: {p}: {e}")
print("    Python sources OK" if ok else "    Python validation FAILED")
sys.exit(0 if ok else 1)
PY
fi

# ── Retire the old kanban-config plugin (it registers the same hooks) ───────
OLD_DIR="$HERMES_HOME/plugins/$OLD_PLUGIN"
if command -v hermes >/dev/null 2>&1; then
  echo "==> Disabling superseded plugin '$OLD_PLUGIN' (if enabled)..."
  HERMES_HOME="$HERMES_HOME" hermes plugins disable "$OLD_PLUGIN" 2>/dev/null || true
elif [ -d "$OLD_DIR" ]; then
  echo "==> NOTE: '$OLD_PLUGIN' is still present. Disable it so hooks don't double-register:"
  echo "      remove '$OLD_PLUGIN' from plugins.enabled in $HERMES_HOME/config.yaml"
fi
if [ "$REMOVE_OLD" -eq 1 ] && [ -d "$OLD_DIR" ]; then
  rm -rf "$OLD_DIR"
  echo "    Removed old plugin dir: $OLD_DIR"
fi

# ── Enable the new plugin ──────────────────────────────────────────────────
if [ "$DO_ENABLE" -eq 1 ]; then
  if command -v hermes >/dev/null 2>&1; then
    echo "==> Enabling plugin via Hermes CLI..."
    HERMES_HOME="$HERMES_HOME" hermes plugins enable "$PLUGIN_NAME" || \
      echo "    (could not auto-enable — enable it manually, see below)"
  else
    echo "==> 'hermes' CLI not on PATH; enable manually:"
    echo "      hermes plugins enable $PLUGIN_NAME"
    echo "    or add '$PLUGIN_NAME' to plugins.enabled in $HERMES_HOME/config.yaml"
  fi
fi

cat <<EOF

✅ Installed: $PLUGIN_NAME -> $TARGET

Your existing board configs (.board-config.json in each board dir) are reused
as-is — they are not tied to the plugin name, so nothing is lost in the rename.

Next steps:
  1. Restart the Hermes gateway/dashboard:   hermes gateway restart
  2. Open the dashboard and find the "Custom Board Configurator" tab
     (loopback may need:  HERMES_DASHBOARD_INSECURE=1 hermes dashboard)
  3. Pick a board and set its working directory / git remote / forbidden paths

Uninstall any time with:  ./uninstall.sh
EOF
