"""lsp-navigate plugin — ask a real language server where things are.

Registers four tools on the ``lsp`` toolset and closes the language
servers when the session ends.
"""

from __future__ import annotations

import logging

from .lsp_client import (
    check_requirements,
    handle_definition,
    handle_hover,
    handle_references,
    handle_workspace_symbols,
)

logger = logging.getLogger(__name__)

_PATH_HINT = (
    "Absolute path to the file. The language server is started in the "
    "workspace root that contains it (the nearest mix.exs / pyproject.toml / "
    "go.mod / Cargo.toml above it)."
)

_POSITION_HINT = (
    "1-based line number of the symbol in the file. The column is optional "
    "and defaults to the start of the line."
)

DEFINITION_SCHEMA = {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": _PATH_HINT},
        "line": {"type": "integer", "description": _POSITION_HINT},
        "column": {"type": "integer",
                   "description": "0-based character offset within the line. Optional."},
        "symbol": {"type": "string",
                   "description": "Name of the symbol on that line, e.g. \"create_task\". "
                                  "Found on the line automatically. Stronger than a column offset."},
    },
    "required": ["path", "line"],
}

REFERENCES_SCHEMA = {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": _PATH_HINT},
        "line": {"type": "integer", "description": _POSITION_HINT},
        "column": {"type": "integer",
                   "description": "0-based character offset within the line. Optional."},
        "symbol": {"type": "string",
                   "description": "Name of the symbol on that line, e.g. \"create_task\". "
                                  "Found on the line automatically. Stronger than a column offset."},
        "include_declaration": {
            "type": "boolean",
            "description": "Include the definition itself in the result. Default false.",
        },
    },
    "required": ["path", "line"],
}

HOVER_SCHEMA = {
    "type": "object",
    "properties": {
        "path": {"type": "string", "description": _PATH_HINT},
        "line": {"type": "integer", "description": _POSITION_HINT},
        "column": {"type": "integer",
                   "description": "0-based character offset within the line. Optional."},
        "symbol": {"type": "string",
                   "description": "Name of the symbol on that line, e.g. \"create_task\". "
                                  "Found on the line automatically. Stronger than a column offset."},
    },
    "required": ["path", "line"],
}

SYMBOLS_SCHEMA = {
    "type": "object",
    "properties": {
        "query": {"type": "string",
                  "description": "Substring to search for in symbol names."},
        "root": {"type": "string",
                 "description": "Workspace root to search. Defaults to the current directory."},
    },
    "required": ["query"],
}

_TOOLS = (
    ("lsp_definition", DEFINITION_SCHEMA, handle_definition,
     "Where is the symbol at this position defined?",
     "\U0001F517"),
    ("lsp_references", REFERENCES_SCHEMA, handle_references,
     "Who uses the symbol at this position?",
     "\U0001F517"),
    ("lsp_hover", HOVER_SCHEMA, handle_hover,
     "What is the type or signature of the expression at this position?",
     "\U0001F52A"),
    ("lsp_workspace_symbols", SYMBOLS_SCHEMA, handle_workspace_symbols,
     "What is defined in this project?",
     "\U0001F5C2"),
)


def _on_session_end(**kwargs) -> None:
    """Close the language servers so they do not outlive the session."""
    try:
        from .lsp_client import _MANAGER
        _MANAGER.shutdown()
    except Exception as exc:  # pragma: no cover — defensive
        logger.debug("lsp-navigate on_session_end failed: %s", exc)


def register(ctx) -> None:
    """Register the four navigation tools (called once by the plugin loader)."""
    for name, schema, handler, description, emoji in _TOOLS:
        ctx.register_tool(
            name=name,
            toolset="lsp",
            schema=schema,
            handler=handler,
            check_fn=check_requirements,
            description=description,
            emoji=emoji,
        )
    ctx.register_hook("on_session_end", _on_session_end)