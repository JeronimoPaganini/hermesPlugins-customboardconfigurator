# Changelog

All notable changes to the **Custom Board Configurator** plugin are documented here.
This project adheres to [Semantic Versioning](https://semver.org/).

## [1.1.0] — 2026-06-25

Productionization + generalization release. Compatible with **Hermes Agent
v0.17.0 (`v2026.6.19`)** and the 0.15.x / 0.16.x line. Per-board settings are
unchanged on disk, so no migration is needed.

### Changed
- **Renamed** from `kanban-config` to `custom-board-configurator` (plugin id,
  dashboard tab "Custom Board Configurator", API mounted at
  `/api/plugins/custom-board-configurator/`). The frontend bundle and stylesheet
  were updated to match. `.board-config.json` files are independent of the plugin
  name, so existing board configuration carries over untouched.
- **Removed all hardcoded paths.** Working-directory isolation no longer relies on
  a baked-in list of personal directories. A board's forbidden directories are now
  computed dynamically as: the working directories of every *other* board, plus any
  paths the board explicitly lists in the new `forbidden_paths` config field.

### Added
- **`forbidden_paths`** per-board config field (settable via the dashboard API
  `PUT /boards/{slug}` and stored in `.board-config.json`) for naming extra
  off-limits directories beyond other boards' working dirs.
- **Robust path-boundary handling.** A board's own working directory and any parent
  or overlapping directory are never forbidden; sibling-prefix paths such as
  `/x/beta_backup` no longer false-match a forbidden `/x/beta`.
- Declared `provides_hooks: [pre_llm_call, pre_tool_call]` in `plugin.yaml`.
- Install / uninstall scripts and this changelog.

### Verified compatible
- Hooks `pre_llm_call`, `pre_tool_call` — present in v0.17.0 `VALID_HOOKS`.
- `hermes_cli.kanban_db.{board_dir, list_boards, write_board_metadata,
  read_board_metadata, create_board, remove_board, board_exists,
  get_current_board, set_current_board, _normalize_board_slug}` — all present and
  signature-compatible (positional/no-arg calls still valid).

### Operational note
- v0.16.0 changed loopback dashboard auth. To reach the **Custom Board
  Configurator** tab on loopback, start the dashboard with
  `HERMES_DASHBOARD_INSECURE=1` (or use the new secure login).

## [1.0.0] — prior

- Original `kanban-config` plugin: per-board working directory, git remote, default
  branch, skills, automation, plus a `pre_tool_call` guard that blocked workers from
  touching a hardcoded set of directories.
