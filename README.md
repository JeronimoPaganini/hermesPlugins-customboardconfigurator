# Custom Board Configurator Plugin for Hermes Agent

**Version 1.1.0** · Compatible with **Hermes Agent v0.17.0 (`v2026.6.19`)** and the 0.15.x / 0.16.x line.

A **pure plugin** — zero modifications to Hermes Agent source code. Safe to install, survives Hermes updates.

Gives every Kanban board its own configuration **and enforces it**: each board's
worker is confined to that board's working directory and is hard-blocked from
touching any other board's directory.

> Formerly shipped as `kanban-config`. This release renames it to
> `custom-board-configurator` and removes all hardcoded paths — see
> [CHANGELOG.md](CHANGELOG.md). Your existing board settings carry over untouched.

## Features

- **Per-board settings tab** in the Hermes Dashboard: working directory, git remote,
  default branch, enabled skills, environment variables, and automation rules.
- **Strict working-directory isolation.** A board's worker may only operate inside
  its own working directory. Every other board's working directory is automatically
  off-limits — computed dynamically, **no hardcoded paths**.
- **`forbidden_paths`**: optionally name extra directories a board must never touch.
- **Two layers of enforcement**:
  1. `pre_llm_call` injects a clear working-directory contract into the worker's context.
  2. `pre_tool_call` hard-**blocks** any `terminal`/`read`/`write`/`edit`/`glob`/`grep`
     call that references a forbidden path (with safe path-boundary matching).
- **Auto-chdir**: the worker starts inside the board's working directory even when the
  workspace is a scratch dir.

## Quick start

```bash
git clone http://192.168.55.109/hermesplugins/cusstomboardconfigurator.git
cd cusstomboardconfigurator
./install.sh           # installs into ~/.hermes/plugins/, disables old kanban-config, enables this
hermes gateway restart # pick up the new dashboard tab
```

To remove it later: `./uninstall.sh`.

## Installation

### Recommended: install script

```bash
./install.sh                 # install + enable; disable superseded kanban-config
```

Options:

| Flag | Effect |
|------|--------|
| `--home /path` | Install into a custom `HERMES_HOME` (or set `HERMES_HOME=/path`) |
| `--no-enable`  | Copy files only; don't touch `config.yaml` |
| `--remove-old` | Also delete the old `kanban-config` plugin directory |

The installer is idempotent (safe to re-run), validates the Python sources, disables
the older `kanban-config` plugin so hooks don't double-register, and enables this
plugin via the `hermes` CLI when it's available.

### Manual alternative

```bash
mkdir -p ~/.hermes/plugins/custom-board-configurator
cp -r ./* ~/.hermes/plugins/custom-board-configurator/
hermes plugins disable kanban-config        # retire the predecessor
hermes plugins enable  custom-board-configurator
```

### Uninstall

```bash
./uninstall.sh            # remove the plugin; per-board settings are preserved
```

## How isolation works

When a Kanban worker runs, Hermes sets `HERMES_KANBAN_BOARD` to the board's slug.
On every turn the plugin:

1. Loads that board's `.board-config.json` and reads its `working_directory`.
2. Computes the **forbidden** directory set:
   - the `working_directory` of **every other board**, plus
   - any paths in this board's `forbidden_paths`,
   - **minus** this board's own directory and any parent/overlapping directory.
3. Injects a "CRITICAL WORKING DIRECTORY ENFORCEMENT" block into the LLM context.
4. Blocks any guarded tool call whose arguments reference a forbidden path.

Path matching is boundary-aware: a forbidden `/srv/beta` will **not** match
`/srv/beta_backup` (different directory), and a board is never blocked from its own
subdirectories.

### Example

Three boards:

| Board | working_directory |
|-------|-------------------|
| `alpha` | `/srv/alpha` |
| `beta`  | `/srv/beta`  |
| `gamma` | `/srv/projects/gamma` |

A worker on **alpha** may freely use `/srv/alpha/**`, but any tool call touching
`/srv/beta` or `/srv/projects/gamma` is blocked with:

```
BLOCKED by custom-board-configurator: board 'alpha' is restricted to /srv/alpha.
Reference to forbidden path '/srv/beta' detected in tool call.
```

To also forbid, say, a shared secrets dir for alpha, set `forbidden_paths`:

```json
// <board-dir>/.board-config.json
{
  "working_directory": "/srv/alpha",
  "git_remote": "git@host:org/alpha.git",
  "git_default_branch": "main",
  "forbidden_paths": ["/srv/secrets"]
}
```

## Dashboard usage

1. Open the Hermes Dashboard (`hermes dashboard`).
2. Open the **"Custom Board Configurator"** tab (in the sidebar, after the Kanban tab).
3. Select a board, then set:
   - **Working directory** — the only place this board's worker may operate.
   - **Git remote** / **default branch** — surfaced to the worker for clone/push.
   - **Enabled skills**, **environment variables**, **automation** settings.
4. Save. Settings are written to that board's `.board-config.json`.

## REST API

All endpoints are under `/api/plugins/custom-board-configurator/`:

| Method | Path | Description |
|--------|------|-------------|
| `GET`    | `/boards`            | List all boards with full config |
| `GET`    | `/boards/{slug}`     | One board's metadata + extended config |
| `POST`   | `/boards`            | Create a board (idempotent) |
| `PUT`    | `/boards/{slug}`     | Update board.json + `.board-config.json` |
| `DELETE` | `/boards/{slug}`     | Remove or archive a board |
| `GET`    | `/boards/{slug}/exists` | Existence check |
| `GET`    | `/current`           | Current (active) board |
| `PUT`    | `/current`           | Set the active board |

`PUT /boards/{slug}` accepts `working_directory`, `git_remote`, `git_default_branch`,
`enabled_skills`, `env`, `forbidden_paths`, and `automation`.

## Architecture

```
custom-board-configurator/
├── plugin.yaml              # Plugin manifest (kind: standalone; provides_hooks)
├── __init__.py              # register(): chdir + pre_llm_call + pre_tool_call enforcement
├── config_manager.py        # read/write board.json + .board-config.json
├── dashboard/
│   ├── manifest.json        # Dashboard tab at /custom-board-configurator
│   ├── plugin_api.py        # Backend REST API (FastAPI router)
│   └── dist/
│       ├── index.js         # Frontend bundle (uses window.__HERMES_PLUGINS__)
│       └── style.css        # Tab styles
├── install.sh / uninstall.sh
├── CHANGELOG.md
└── README.md
```

No build step is required — `dist/index.js` and `dist/style.css` are shipped ready to use.

## Troubleshooting

### Tab not appearing
1. Check that the plugin is enabled: `hermes plugins list`
2. Make sure the old `kanban-config` is **disabled** (the installer does this).
3. Restart the dashboard: `hermes gateway restart`.
4. **On Hermes ≥ 0.16.0**, loopback dashboard access requires
   `HERMES_DASHBOARD_INSECURE=1 hermes dashboard` (or use the secure login).

### A worker isn't being confined
1. Confirm the board has a `working_directory` set (no working dir ⇒ no enforcement).
2. Confirm the worker process has `HERMES_KANBAN_BOARD` set to the board slug.
3. Check the logs for `custom-board-configurator: board=… BLOCKED tool=…` lines.
4. If a tool name slips through, the log prints an `UNGUARDED tool=…` warning — add it
   to `guarded_tools` in `__init__.py`.

## License

MIT
