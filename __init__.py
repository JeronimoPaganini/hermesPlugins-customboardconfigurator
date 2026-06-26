"""Custom Board Configurator — per-board configuration + working-directory enforcement.

This plugin gives each Kanban board its own configuration (working directory, git
remote, default branch, enabled skills, automation rules) and **enforces** that a
board's worker only ever touches its own working directory.

Isolation is computed dynamically — there are no hardcoded paths. A board's
"forbidden" directories are:

  * the working directories of every *other* board, plus
  * any explicit paths listed in the board's ``forbidden_paths`` config.

The board's own working directory (and anything inside it) is never forbidden.
"""
from __future__ import annotations
import json
import logging
import os
import re
from typing import Any

logger = logging.getLogger(__name__)


def register(ctx):
    """Register plugin hooks and apply board config to kanban workers."""
    logger.info("custom-board-configurator plugin loaded")

    # Immediately chdir to board's working directory so the worker starts
    # in the correct repo even when workspace_kind=scratch.
    board_slug = os.environ.get("HERMES_KANBAN_BOARD")
    if board_slug:
        try:
            from .config_manager import load_board_config
            config = load_board_config(board_slug)
            wd = config.get("working_directory")
            if wd:
                os.chdir(wd)
                logger.info(
                    "custom-board-configurator: chdir to board '%s' working_directory: %s",
                    board_slug, wd,
                )
        except Exception:
            logger.warning(
                "custom-board-configurator: chdir failed for board %s", board_slug
            )

    def on_pre_llm_call(**kwargs):
        try:
            return _build_board_context()
        except Exception:
            return None

    ctx.register_hook("pre_llm_call", on_pre_llm_call)

    def on_pre_tool_call(**kwargs):
        try:
            return _check_tool_guard(**kwargs)
        except Exception:
            return None

    ctx.register_hook("pre_tool_call", on_pre_tool_call)


# ── Path helpers ───────────────────────────────────────────────────────────
def _norm(path: str) -> str:
    """Normalise a path for comparison (expand ~, collapse .., strip trailing /)."""
    return os.path.normpath(os.path.expanduser(path))


def _is_within(child: str, parent: str) -> bool:
    """True if ``child`` is ``parent`` or lives underneath it."""
    try:
        return os.path.commonpath([child, parent]) == parent
    except ValueError:
        # Different drives / relative-vs-absolute — treat as unrelated.
        return False


def _disjoint(a: str, b: str) -> bool:
    """True if neither path contains the other (safe to forbid ``a`` vs board ``b``)."""
    return not _is_within(a, b) and not _is_within(b, a)


def _forbidden_dirs(board_slug: str, wd: str, config: dict) -> list[str]:
    """Compute the directories this board's worker must not touch.

    Forbidden = working directories of all OTHER boards, plus any explicit
    ``forbidden_paths`` from this board's config — excluding this board's own
    working directory and anything that overlaps with it.
    """
    wd_n = _norm(wd)
    forbidden: set[str] = set()

    # 1) Working directories of every other board.
    try:
        from .config_manager import get_all_boards
        for b in get_all_boards():
            if b.get("slug") == board_slug:
                continue
            other_wd = b.get("working_directory")
            if other_wd:
                forbidden.add(_norm(other_wd))
    except Exception:
        logger.warning(
            "custom-board-configurator: could not enumerate boards for isolation"
        )

    # 2) Explicit forbidden paths declared on this board.
    for d in config.get("forbidden_paths") or []:
        if d:
            forbidden.add(_norm(d))

    # Never forbid the board's own working directory (or overlapping paths).
    return sorted(d for d in forbidden if _disjoint(d, wd_n))


def _build_board_context() -> dict | None:
    """Build context string from board config for kanban workers.

    Called from the ``pre_llm_call`` hook on every LLM turn.  Returns
    ``None`` when the current process is not a kanban worker.
    """
    board_slug = os.environ.get("HERMES_KANBAN_BOARD")
    if not board_slug:
        return None

    from .config_manager import load_board_config

    config = load_board_config(board_slug)
    wd = config.get("working_directory")
    if not wd:
        return None

    git_remote = config.get("git_remote") or ""
    git_branch = config.get("git_default_branch") or ""
    forbidden = _forbidden_dirs(board_slug, wd, config)

    parts = [
        "## CRITICAL WORKING DIRECTORY ENFORCEMENT",
        "",
        "This board (" + board_slug + ") has a STRICTLY ENFORCED working directory:",
        "  " + wd,
        "",
        "You MUST do ALL your work inside this directory.",
    ]
    if forbidden:
        parts.append(
            "You MUST NEVER cd to, read, write, modify, or run git commands in:"
        )
        for d in forbidden:
            parts.append("  " + d + " — ABSOLUTELY FORBIDDEN")
    parts.append("")
    if git_remote:
        parts.append("Board git remote: " + git_remote)
    if git_branch:
        parts.append("Board default branch: " + git_branch)
    parts.append("")
    parts.append(
        "If the source code needs to be cloned or fetched, do it INSIDE "
        + wd
        + " using the existing git repo already present there."
    )
    parts.append(
        "The task workspace ($HERMES_KANBAN_WORKSPACE) is the only other "
        "directory you may write to."
    )
    parts.append(
        "VIOLATION: Any tool call that touches a forbidden directory will be "
        "BLOCKED by the pre_tool_call guard. This is a hard enforcement, "
        "not a suggestion."
    )

    return {"context": "\n".join(parts) + "\n"}


def _check_tool_guard(**kwargs) -> dict | None:
    """Block bash/edit/write tool calls targeting forbidden directories.

    Called from the ``pre_tool_call`` hook.  Returns ``{"action": "block",
    "message": "..."}`` when a tool call would touch a path that doesn't
    belong to the current board.
    """
    board_slug = os.environ.get("HERMES_KANBAN_BOARD")
    if not board_slug:
        return None

    from .config_manager import load_board_config

    config = load_board_config(board_slug)
    wd = config.get("working_directory")
    if not wd:
        return None

    tool_name = kwargs.get("tool_name", "")
    args = kwargs.get("args", {}) or {}

    # Only guard tools that can touch the filesystem.
    # WARNING: Hermes agent tool names match the OpenAI/Anthropic tool schema.
    # "terminal" is the shell execution tool (NOT "bash").
    # Any misspelling here = no enforcement — workers will touch forbidden paths.
    guarded_tools = {
        "terminal", "bash", "write", "edit", "write_file", "edit_file",
        "read", "read_file", "glob", "grep",
    }
    if tool_name not in guarded_tools:
        logger.warning(
            "custom-board-configurator: board=%s UNGUARDED tool='%s' passed through "
            "— add to guarded_tools",
            board_slug, tool_name,
        )
        return None

    forbidden = _forbidden_dirs(board_slug, wd, config)
    if not forbidden:
        return None

    all_args_str = json.dumps(args)
    for d in forbidden:
        # Match the forbidden path at a path boundary: it must be followed by a
        # separator, quote, whitespace, shell metachar, or end-of-string — NOT by
        # a letter/digit/underscore (which would be a different, longer path).
        pattern = re.escape(d) + '(?=[/\"\'\\s\\);|&$<>]|$)'
        if re.search(pattern, all_args_str):
            logger.warning(
                "custom-board-configurator: board=%s BLOCKED tool=%s for path=%s",
                board_slug, tool_name, d,
            )
            return {
                "action": "block",
                "message": (
                    "BLOCKED by custom-board-configurator: board '" + board_slug
                    + "' is restricted to " + wd
                    + ". Reference to forbidden path '" + d
                    + "' detected in tool call."
                ),
            }

    return None
