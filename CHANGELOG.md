# Changelog

All notable changes to the **Custom Board Configurator** plugin are documented here.
This project adheres to [Semantic Versioning](https://semver.org/).

## [1.0.0] — 2026-06-25

First public release. A pure plugin — no changes to Hermes Agent source. Compatible
with **Hermes Agent v0.17.0 (`v2026.6.19`)** and the 0.15.x / 0.16.x line.
(Supersedes an internal `kanban-config` prototype; per-board `.board-config.json`
files are reused as-is, so existing board settings carry over.)

### Features
- Dashboard **"Custom Board Configurator"** tab for per-board settings: working
  directory, git remote, default branch, enabled skills, environment variables, and
  automation rules.
- **Strict working-directory isolation with no hardcoded paths.** A board's forbidden
  directories are computed dynamically from the working directories of all *other*
  boards plus an optional per-board `forbidden_paths` field — minus the board's own and
  any overlapping/parent directory.
- Two enforcement layers: `pre_llm_call` injects a working-directory contract into the
  worker's context; `pre_tool_call` hard-**blocks** guarded tool calls
  (`terminal`/`read`/`write`/`edit`/`glob`/`grep`) that reference a forbidden path.
  Matching is path-boundary safe (`/x/beta_backup` does not match a forbidden `/x/beta`).
- Auto-chdir into the board's working directory when a worker starts.
- Install / uninstall scripts (`HERMES_HOME`-aware, idempotent; the installer disables
  the predecessor `kanban-config` so hooks don't double-register).

### Compatibility notes
- Hooks `pre_llm_call` / `pre_tool_call` are present in v0.17.0 `VALID_HOOKS`.
- Uses `hermes_cli.kanban_db` (`board_dir`, `list_boards`, `read`/`write_board_metadata`,
  `create`/`remove_board`, `board_exists`, `get`/`set_current_board`,
  `_normalize_board_slug`) — all signature-compatible.
- On Hermes ≥ 0.16.0, loopback dashboard access requires `HERMES_DASHBOARD_INSECURE=1`
  (or the new secure login) to reach the tab.
