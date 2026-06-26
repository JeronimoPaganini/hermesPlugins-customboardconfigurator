"""Board config manager — reads/writes board.json + extended .board-config.json."""
from __future__ import annotations
import json
import logging
import os
from pathlib import Path
from typing import Any, Optional
from hermes_cli import kanban_db
logger = logging.getLogger(__name__)
BOARD_CONFIG_FILENAME = ".board-config.json"
def _board_config_path(slug: str) -> Path:
    return kanban_db.board_dir(slug) / BOARD_CONFIG_FILENAME
def _default_board_config(board_slug: str) -> dict:
    return {
        "working_directory": None,
        "git_remote": None,
        "git_default_branch": "main",
        "enabled_skills": [],
        "env": {},
        "forbidden_paths": [],
        "automation": {
            "auto_decompose": True,
            "auto_decompose_per_tick": 3,
            "dispatch_interval_seconds": 60,
            "failure_limit": 2,
            "dispatch_stale_timeout_seconds": 14400,
            "max_spawn": 2,
        },
    }
def load_board_config(slug: str) -> dict:
    config = _default_board_config(slug)
    p = _board_config_path(slug)
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                config.update(data)
        except (OSError, json.JSONDecodeError) as e:
            logger.warning("Failed to read board config for %s: %s", slug, e)
    return config
def save_board_config(slug: str, config: dict) -> dict:
    merged = load_board_config(slug)
    merged.update(config)
    p = _board_config_path(slug)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return merged
def get_all_boards() -> list[dict]:
    boards = kanban_db.list_boards()
    for b in boards:
        slug = b["slug"]
        cfg = load_board_config(slug)
        b["working_directory"] = cfg.get("working_directory") or b.get("default_workdir")
        b["git_remote"] = cfg.get("git_remote")
        b["git_default_branch"] = cfg.get("git_default_branch", "main")
        b["enabled_skills"] = cfg.get("enabled_skills", [])
        b["env"] = cfg.get("env", {})
        b["forbidden_paths"] = cfg.get("forbidden_paths", [])
        b["automation"] = cfg.get("automation", _default_board_config(slug)["automation"])
    return boards
def update_board_settings(
    slug: str,
    *,
    name: Optional[str] = None,
    description: Optional[str] = None,
    icon: Optional[str] = None,
    color: Optional[str] = None,
    archived: Optional[bool] = None,
    working_directory: Optional[str] = None,
    git_remote: Optional[str] = None,
    git_default_branch: Optional[str] = None,
    enabled_skills: Optional[list[str]] = None,
    env: Optional[dict[str, str]] = None,
    forbidden_paths: Optional[list[str]] = None,
    automation: Optional[dict[str, Any]] = None,
) -> dict:
    kanban_db.write_board_metadata(
        slug,
        name=name,
        description=description,
        icon=icon,
        color=color,
        archived=archived,
        default_workdir=working_directory,
    )
    extra = {}
    if working_directory is not None:
        extra["working_directory"] = working_directory
    if git_remote is not None:
        extra["git_remote"] = git_remote
    if git_default_branch is not None:
        extra["git_default_branch"] = git_default_branch
    if enabled_skills is not None:
        extra["enabled_skills"] = enabled_skills
    if env is not None:
        extra["env"] = env
    if forbidden_paths is not None:
        extra["forbidden_paths"] = forbidden_paths
    if automation is not None:
        extra["automation"] = automation
    if extra:
        save_board_config(slug, extra)
    return get_all_boards()
