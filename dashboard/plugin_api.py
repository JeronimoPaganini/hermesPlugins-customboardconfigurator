"""Custom Board Configurator Dashboard API — mounted at /api/plugins/custom-board-configurator/."""
from __future__ import annotations
import json
import logging
import os
from pathlib import Path
from typing import Any, Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel
from hermes_cli import kanban_db
logger = logging.getLogger(__name__)
router = APIRouter()
# ── Board config helpers (mirrors config_manager.py) ───────────────────
BOARD_CONFIG_FILENAME = ".board-config.json"
def _board_config_path(slug: str) -> Path:
    return kanban_db.board_dir(slug) / BOARD_CONFIG_FILENAME
def _default_board_config() -> dict:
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
def _load_board_config(slug: str) -> dict:
    config = _default_board_config()
    p = _board_config_path(slug)
    if p.exists():
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                config.update(data)
        except (OSError, json.JSONDecodeError) as e:
            logger.warning("Failed to read board config for %s: %s", slug, e)
    return config
def _save_board_config(slug: str, config: dict) -> dict:
    merged = _load_board_config(slug)
    merged.update(config)
    p = _board_config_path(slug)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(merged, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    return merged
def _get_all_boards() -> list[dict]:
    boards = kanban_db.list_boards()
    for b in boards:
        slug = b["slug"]
        cfg = _load_board_config(slug)
        b["working_directory"] = cfg.get("working_directory") or b.get("default_workdir")
        b["git_remote"] = cfg.get("git_remote")
        b["git_default_branch"] = cfg.get("git_default_branch", "main")
        b["enabled_skills"] = cfg.get("enabled_skills", [])
        b["env"] = cfg.get("env", {})
        b["forbidden_paths"] = cfg.get("forbidden_paths", [])
        b["automation"] = cfg.get("automation", _default_board_config()["automation"])
    return boards
def _update_board_settings(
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
        _save_board_config(slug, extra)
    return _get_all_boards()
# ── Pydantic models ──────────────────────────────────────────────────────
class CreateBoardBody(BaseModel):
    slug: str
    name: str = ""
    description: str = ""
    icon: str = ""
    color: str = ""
    working_directory: str = ""
    git_remote: str = ""
    git_default_branch: str = "main"
class UpdateBoardBody(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    icon: Optional[str] = None
    color: Optional[str] = None
    archived: Optional[bool] = None
    working_directory: Optional[str] = None
    git_remote: Optional[str] = None
    git_default_branch: Optional[str] = None
    enabled_skills: Optional[list[str]] = None
    env: Optional[dict[str, str]] = None
    forbidden_paths: Optional[list[str]] = None
    automation: Optional[dict[str, Any]] = None
class SetCurrentBody(BaseModel):
    slug: str
# ── Endpoints ────────────────────────────────────────────────────────────
@router.get("/boards")
async def list_boards():
    """Return all boards with full config."""
    try:
        return _get_all_boards()
    except Exception as e:
        raise HTTPException(500, str(e))
@router.get("/boards/{slug}")
async def get_board(slug: str):
    """Return a single board's metadata + extended config."""
    try:
        try:
            normed = kanban_db._normalize_board_slug(slug)
        except ValueError as e:
            raise HTTPException(400, str(e))
        if not normed or not kanban_db.board_exists(normed):
            raise HTTPException(404, f"Board {slug!r} not found")
        meta = kanban_db.read_board_metadata(normed)
        cfg = _load_board_config(normed)
        meta.update(cfg)
        return meta
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))
@router.post("/boards")
async def create_board(body: CreateBoardBody):
    """Create a new board with settings. Idempotent."""
    try:
        try:
            normed = kanban_db._normalize_board_slug(body.slug)
        except ValueError as e:
            raise HTTPException(400, str(e))
        if not normed:
            raise HTTPException(400, "Slug is required")
        if kanban_db.board_exists(normed):
            raise HTTPException(409, f"Board {normed!r} already exists")
        meta = kanban_db.create_board(
            normed,
            name=body.name or None,
            description=body.description or None,
            icon=body.icon or None,
            color=body.color or None,
            default_workdir=body.working_directory or None,
        )
        extra = {}
        if body.working_directory:
            extra["working_directory"] = body.working_directory
        if body.git_remote:
            extra["git_remote"] = body.git_remote
        extra["git_default_branch"] = body.git_default_branch or "main"
        if extra:
            _save_board_config(normed, extra)
        return {**meta, **extra}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))
@router.put("/boards/{slug}")
async def update_board(slug: str, body: UpdateBoardBody):
    """Update board.json + .board-config.json for a board."""
    try:
        try:
            normed = kanban_db._normalize_board_slug(slug)
        except ValueError as e:
            raise HTTPException(400, str(e))
        if not normed or not kanban_db.board_exists(normed):
            raise HTTPException(404, f"Board {slug!r} not found")
        result = _update_board_settings(
            normed,
            name=body.name,
            description=body.description,
            icon=body.icon,
            color=body.color,
            archived=body.archived,
            working_directory=body.working_directory,
            git_remote=body.git_remote,
            git_default_branch=body.git_default_branch,
            enabled_skills=body.enabled_skills,
            env=body.env,
            forbidden_paths=body.forbidden_paths,
            automation=body.automation,
        )
        for b in result:
            if b["slug"] == normed:
                return b
        return kanban_db.read_board_metadata(normed)
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))
@router.delete("/boards/{slug}")
async def remove_board(slug: str, archive: bool = Query(True)):
    """Remove or archive a board."""
    try:
        try:
            normed = kanban_db._normalize_board_slug(slug)
        except ValueError as e:
            raise HTTPException(400, str(e))
        if not normed:
            raise HTTPException(400, "Slug is required")
        if normed == "default":
            raise HTTPException(400, "The default board cannot be removed")
        if not kanban_db.board_exists(normed):
            raise HTTPException(404, f"Board {slug!r} not found")
        try:
            result = kanban_db.remove_board(normed, archive=archive)
        except ValueError as e:
            raise HTTPException(400, str(e))
        return result
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))
@router.get("/boards/{slug}/exists")
async def check_board_exists(slug: str):
    """Check if a board exists."""
    try:
        try:
            normed = kanban_db._normalize_board_slug(slug)
        except ValueError:
            return {"exists": False}
        return {"exists": kanban_db.board_exists(normed)}
    except Exception as e:
        raise HTTPException(500, str(e))
@router.get("/current")
async def get_current():
    """Get current board slug + metadata."""
    try:
        slug = kanban_db.get_current_board()
        meta = kanban_db.read_board_metadata(slug)
        cfg = _load_board_config(slug)
        meta.update(cfg)
        return meta
    except Exception as e:
        raise HTTPException(500, str(e))
@router.put("/current")
async def set_current(body: SetCurrentBody):
    """Set the current (active) board."""
    try:
        try:
            normed = kanban_db._normalize_board_slug(body.slug)
        except ValueError as e:
            raise HTTPException(400, str(e))
        if not normed or not kanban_db.board_exists(normed):
            raise HTTPException(404, f"Board {body.slug!r} not found")
        path = kanban_db.set_current_board(normed)
        return {"slug": normed, "path": str(path)}
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(500, str(e))
