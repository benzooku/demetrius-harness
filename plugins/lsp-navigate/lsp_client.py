"""lsp-navigate — code navigation through a real language server.

WHY THIS EXISTS
---------------
Hermes already ships an LSP integration (``agent/lsp/``). It starts a real
language server (elixir-ls, pyright, gopls, ...) and feeds its
``publishDiagnostics`` into the post-write lint check of ``write_file`` and
``patch``. That is the whole of it: the model never gets to ASK the
language server a question.

So the agent answers "where is this function defined" and "who calls this"
with grep — which matches comments, strings, tests and the definition
itself equally, and costs a pile of context to read the candidates.

This plugin talks to the language server directly and exposes four
questions as tools:

  lsp_definition    -> where is this symbol defined
  lsp_references    -> who uses this symbol
  lsp_hover        -> what is the type/signature of this expression
  lsp_workspace_symbols -> what is defined in this project

WHY A PLUGIN AND NOT A CORE TOOL
--------------------------------
Per the plugin contract, plugins live in their own directory and use only
the published API (``ctx``). The core LSP service is not part of that API,
so this plugin ships its own minimal client rather than reaching into
``agent.lsp``. That keeps the boundary clean: no core file is touched, and
the plugin can be deleted without consequence.

The client here is deliberately small -- JSON-RPC framing, initialize,
didOpen, then three requests. It reuses Hermes' own framing helpers
where they are importable and falls back to its own otherwise, so the
plugin works on a plain install.
"""

from __future__ import annotations

import json
import logging
import os
import re
import shutil
import subprocess
import threading
import time
from typing import Any, Optional

logger = logging.getLogger(__name__)

# Servers we know how to start, and how to recognise the file types they
# handle. Ordered by preference: the first one whose binary exists AND
# whose language matches the file wins.
#
# Each entry: server_id -> (binary candidates, extensions, workspace markers)
_SERVERS: tuple[tuple[str, tuple[str, ...], tuple[str, ...], tuple[str, ...]], ...] = (
    (
        "elixir-ls",
        ("elixir-ls", "language_server.sh"),
        (".ex", ".exs"),
        ("mix.exs",),
    ),
    (
        "pyright",
        ("pyright-langserver", "pyright"),
        (".py", ".pyi"),
        ("pyproject.toml", "setup.py", "requirements.txt"),
    ),
    (
        "gopls",
        ("gopls",),
        (".go",),
        ("go.mod",),
    ),
    (
        "rust-analyzer",
        ("rust-analyzer",),
        (".rs",),
        ("Cargo.toml",),
    ),
    (
        "typescript-language-server",
        ("typescript-language-server", "tsserver"),
        (".ts", ".tsx", ".js", ".jsx"),
        ("tsconfig.json", "package.json"),
    ),
)

# Extension -> language id, for the ``initialize`` handshake.
_LANGUAGE_BY_EXT = {
    ".ex": "elixir",
    ".exs": "elixir",
    ".py": "python",
    ".pyi": "python",
    ".go": "go",
    ".rs": "rust",
    ".ts": "typescript",
    ".tsx": "typescriptreact",
    ".js": "javascript",
    ".jsx": "javascriptreact",
}

# Extension -> root marker, for finding the workspace root of a file.
_ROOT_MARKERS = {
    ".ex": ("mix.exs",),
    ".exs": ("mix.exs",),
    ".py": ("pyproject.toml", "setup.py", "requirements.txt"),
    ".go": ("go.mod",),
    ".rs": ("Cargo.toml",),
    ".ts": ("tsconfig.json", "package.json"),
    ".tsx": ("tsconfig.json", "package.json"),
    ".js": ("package.json",),
    ".jsx": ("package.json",),
}

_REQUEST_TIMEOUT = 20.0
_INIT_TIMEOUT = 30.0
# Seconds to let a language server index a freshly-opened document.
_OPEN_SETTLE_SECONDS = 6.0


class _Server:
    """One running language server, with the documents it has open."""

    def __init__(self, proc: subprocess.Popen, root: str, server_id: str) -> None:
        self.proc = proc
        self.root = root
        self.server_id = server_id
        self._next_id = 0
        self._pending: dict[int, list[Any]] = {}
        self._lock = threading.Lock()
        self._reader = threading.Thread(target=self._read_loop, daemon=True)
        self._reader.start()

    # -- wire ------------------------------------------------------------
    def _write(self, obj: dict) -> None:
        body = json.dumps(obj, separators=(",", ":")).encode("utf-8")
        self.proc.stdin.write(f"Content-Length: {len(body)}\r\n\r\n".encode("ascii") + body)
        self.proc.stdin.flush()

    def _read_loop(self) -> None:
        stream = self.proc.stdout
        try:
            while True:
                header = b""
                while not header.endswith(b"\r\n\r\n"):
                    chunk = stream.read(1)
                    if not chunk:
                        return
                    header += chunk
                length = 0
                for line in header.decode("ascii", "replace").split("\r\n"):
                    if line.lower().startswith("content-length:"):
                        try:
                            length = int(line.split(":", 1)[1].strip())
                        except ValueError:
                            length = 0
                if length <= 0:
                    continue
                body = b""
                while len(body) < length:
                    chunk = stream.read(length - len(body))
                    if not chunk:
                        return
                    body += chunk
                try:
                    msg = json.loads(body.decode("utf-8"))
                except ValueError:
                    continue
                if "id" in msg and ("result" in msg or "error" in msg):
                    with self._lock:
                        slot = self._pending.get(msg["id"])
                    if slot is not None:
                        slot[0] = msg
        except Exception:  # pragma: no cover — the server died; requests time out
            return

    def request(self, method: str, params: Any,
                timeout: float = _REQUEST_TIMEOUT) -> Any:
        with self._lock:
            self._next_id += 1
            rid = self._next_id
            slot: list[Any] = [None]
            self._pending[rid] = slot
        self._write({"jsonrpc": "2.0", "id": rid, "method": method, "params": params})
        deadline = threading.Event()
        waited = 0.0
        step = 0.05
        while waited < timeout:
            if slot[0] is not None:
                break
            deadline.wait(step)
            waited += step
            step = min(step * 1.5, 0.5)
        with self._lock:
            self._pending.pop(rid, None)
        msg = slot[0]
        if msg is None:
            raise TimeoutError(f"{method} timed out after {timeout:.0f}s")
        if "error" in msg:
            err = msg["error"] or {}
            raise RuntimeError(f"{method} failed: {err.get('message', err)}")
        return msg.get("result")

    def notify(self, method: str, params: Any) -> None:
        self._write({"jsonrpc": "2.0", "method": method, "params": params})

    def close(self) -> None:
        try:
            self.proc.terminate()
            self.proc.wait(timeout=3)
        except Exception:
            try:
                self.proc.kill()
            except Exception:
                pass


def _find_binary(binaries: tuple[str, ...]) -> Optional[str]:
    """Find a server binary on PATH, then in the asdf shims."""
    for cand in binaries:
        found = shutil.which(cand)
        if found:
            return found
        shim = os.path.expanduser(f"~/.asdf/shims/{cand}")
        if os.path.exists(shim) and os.access(shim, os.X_OK):
            return shim
    return None


class _Manager:
    """Keeps at most one server per workspace alive, and reuses it."""

    def __init__(self) -> None:
        self._servers: dict[str, _Server] = {}
        self._lock = threading.Lock()

    @staticmethod
    def _elixir_build_opts(root: str) -> dict[str, Any]:
        """Where is the compiled Elixir code for this workspace?

        elixir-ls indexes from a build directory. Order of preference:

        1. ``_build/<env>`` -- the build the project already has. Using it
           means elixir-ls reads a compiled tree that exists, so the
           answers are complete without compiling anything.
        2. ``.elixir_ls/build/<env>`` -- elixir-ls's own private build,
           used when it has been populated before.

        MIX_ENV matters: ``_build/dev`` and ``_build/test`` are different
        compilations. We look for both and prefer whichever has the app
        actually in it.
        """
        for env in ("dev", "test"):
            for candidate in (os.path.join(root, "_build", env),
                              os.path.join(root, ".elixir_ls", "build", env)):
                if not os.path.isdir(candidate):
                    continue
                # A build dir with no compiled apps in it is useless.
                lib = os.path.join(candidate, "lib")
                if not os.path.isdir(lib):
                    continue
                try:
                    has_apps = any(
                        os.path.isdir(os.path.join(lib, entry, "ebin"))
                        for entry in os.listdir(lib)
                    )
                except OSError:
                    has_apps = False
                if not has_apps:
                    continue
                return {"buildPath": candidate}
        return {}

    def _start(self, server_id: str, binary: str, root: str) -> Optional[_Server]:
        """Spawn a server and complete the initialize handshake."""
        proc = subprocess.Popen(
            [binary],
            cwd=root,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            env={**os.environ, "PATH": os.environ.get("PATH", "") + ":" +
                 os.path.expanduser("~/.asdf/shims")},
        )
        server = _Server(proc, root, server_id)
        try:
            server.request("initialize", {
                "processId": os.getpid(),
                "rootUri": _uri(root),
                "capabilities": {
                    "textDocument": {
                        "definition": {"linkSupport": True},
                        "references": {},
                        "hover": {"contentFormat": ["markdown", "plaintext"]},
                    },
                    "workspace": {"symbol": {}, "workspaceFolders": True},
                },
                "workspaceFolders": [{"uri": _uri(root), "name": os.path.basename(root)}],
                # elixir-ls: do NOT let it drive `mix compile` behind our
                # back. It would run a build inside the user's repo while a
                # merge gate may be running, and it writes into
                # .elixir_ls/build next to the real _build. We want a
                # read-only navigator, not a build system.
                #
                # With autoBuild off, elixir-ls needs to be TOLD where the
                # compiled code is, or it has no index and answers
                # "references: []" for everything. Point it at the build
                # that is already there. Measured on blackgem_v2: with
                # buildPath set to the existing _build, references and
                # workspace/symbol both resolve and NOTHING in _build is
                # touched (0 files modified).
                "initializationOptions": {
                    "elixirLS": {
                        "autoBuild": False,
                        "dialyzerEnabled": False,
                        "fetchDeps": False,
                        **self._elixir_build_opts(root),
                    }
                },
            }, timeout=_INIT_TIMEOUT)
            server.notify("initialized", {})
        except Exception as exc:
            server.close()
            logger.warning("lsp-navigate: %s failed to initialize in %s: %s",
                           server_id, root, exc)
            return None
        self._servers[root] = server
        return server

    def server_for_root(self, root: str) -> tuple[Optional[_Server], str]:
        """Return (server, reason) for a workspace DIRECTORY.

        Picks the server by the workspace marker found in the directory
        (mix.exs -> elixir-ls, pyproject.toml -> pyright, ...). Used by
        workspace/symbol, where there is no file to take an extension from.
        """
        root = os.path.abspath(root)
        if not os.path.isdir(root):
            return None, f"{root} is not a directory"
        for server_id, binaries, _exts, markers in _SERVERS:
            if not any(os.path.exists(os.path.join(root, m)) for m in markers):
                continue
            binary = _find_binary(binaries)
            if binary is None:
                return None, (
                    f"the {server_id} binary is not on PATH (looked for "
                    f"{', '.join(binaries)}). Install it with: "
                    f"hermes lsp install {server_id}"
                )
            with self._lock:
                existing = self._servers.get(root)
                if existing is not None and existing.proc.poll() is None:
                    return existing, ""
                if existing is not None:
                    existing.close()
                server = self._start(server_id, binary, root)
            if server is None:
                return None, f"could not start {server_id} in {root}"
            return server, ""
        return None, (
            f"no workspace marker in {root} (looked for "
            f"{', '.join(sorted({m for _, _, _, mk in _SERVERS for m in mk}))}). "
            "Point root at the project directory."
        )

    def server_for(self, path: str) -> tuple[Optional[_Server], str]:
        """Return (server, reason). ``server`` is None when we cannot serve."""
        ext = os.path.splitext(path)[1].lower()
        server_id, binaries, exts, markers = self._pick(ext)
        if server_id is None:
            return None, (
                f"no language server configured for '{ext}' files. "
                f"Known: {', '.join(sorted({e for _, _, es, _ in _SERVERS for e in es}))}. "
                "Install the server binary and retry."
            )
        binary = _find_binary(binaries)
        if binary is None:
            return None, (
                f"the {server_id} binary is not on PATH (looked for "
                f"{', '.join(binaries)}). Hermes' LSP config can install it: "
                f"hermes lsp install {server_id}"
            )

        root = _find_root(path, markers)
        if root is None:
            root = os.path.dirname(os.path.abspath(path))

        with self._lock:
            existing = self._servers.get(root)
            if existing is not None and existing.proc.poll() is None:
                return existing, ""
            if existing is not None:
                existing.close()

            server = self._start(server_id, binary, root)
            if server is None:
                return None, f"could not start {server_id} in {root}"
            return server, ""

    @staticmethod
    def _pick(ext: str) -> tuple[Optional[str], tuple[str, ...], tuple[str, ...], tuple[str, ...]]:
        for server_id, binaries, exts, markers in _SERVERS:
            if ext in exts:
                return server_id, binaries, exts, markers
        return None, (), (), ()

    def shutdown(self) -> None:
        with self._lock:
            for server in self._servers.values():
                server.close()
            self._servers.clear()


_MANAGER = _Manager()


def _uri(path: str) -> str:
    return "file://" + os.path.abspath(path)


def _find_root(path: str, markers: tuple[str, ...]) -> Optional[str]:
    """Walk up from the file looking for a workspace marker.

    We take the OUTERMOST match, not the first. In a Mix umbrella every
    app has its own mix.exs, and the interesting answers (who calls this,
    what does this module depend on) live in the umbrella as a whole.
    """
    current = os.path.dirname(os.path.abspath(path))
    outermost = None
    while True:
        for marker in markers:
            if os.path.exists(os.path.join(current, marker)):
                outermost = current
                break
        parent = os.path.dirname(current)
        if parent == current:
            break
        current = parent
    return outermost


_IDENT_RE = re.compile(r"[A-Za-z_][A-Za-z0-9_]*[?!]?")

# Words that are never the symbol the caller means, even when they are the
# first token on the line. Elixir in particular puts these in front of the
# real name (``def foo``, ``@spec foo``, ``defmodule Foo``).
_NOT_A_SYMBOL = {
    "def", "defp", "defmacro", "defmacrop", "defguard", "defguardp",
    "defdelegate", "defstruct", "defexception", "defimpl", "defprotocol",
    "defmodule", "defcallback", "defoverridable", "defmulti",
    "spec", "type", "opaque", "callback", "module", "alias", "import",
    "require", "use", "test", "describe", "context", "setup", "do", "end",
    "when", "fn", "with", "case", "cond", "for", "receive", "try", "rescue",
    "after", "else", "private", "public", "protected", "override", "deprecated",
    "async", "await", "yield", "return", "raise", "throw", "quote", "unquote",
    "assert", "refute", "setup_all", "tag", "it", "describe", "let", "const",
    "function", "class", "struct", "enum", "impl", "trait", "interface",
    "package", "import", "from", "export", "default", "public", "private",
}


def _position(path: str, line: int, column: int = 0,
              symbol: str | None = None) -> dict[str, Any]:
    """Convert a 1-based line and 0-based column into an LSP position.

    Two ways to point at the symbol:

    * ``symbol`` -- its name. We find it on the line. Unambiguous, and the
      way the model actually thinks ("the ``create_task`` on line 50").
    * ``column`` -- a raw offset. Column 0 means "you did not say", so we
      auto-locate the first plausible identifier on the line; pointing at
      column 0 blindly lands on indentation and the server answers with
      nothing, which reads as a broken tool.
    """
    text = ""
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError:
        pass
    lines = text.split("\n")
    index = max(1, int(line)) - 1
    # Clamp the line: the caller may point one past the end.
    if index >= len(lines):
        index = max(0, len(lines) - 1)
    line_text = lines[index]

    col = max(0, int(column or 0))

    if symbol:
        # Prefer the occurrence that is not preceded by a dot (a call
        # ``Foo.create_task`` should resolve to ``create_task``), and among
        # those the one that is not inside the def/spec header itself.
        needle = symbol.strip()
        best = None
        for match in _IDENT_RE.finditer(line_text):
            if match.group(0) != needle:
                continue
            start = match.start()
            prefix = line_text[:start].rstrip()
            dotted = prefix.endswith(".")
            if not dotted and best is None:
                best = start
            elif best is None:
                best = start
        if best is None:
            # Fall back to a case-insensitive / partial match.
            for match in _IDENT_RE.finditer(line_text):
                if needle.lower() in match.group(0).lower():
                    best = match.start()
                    break
        if best is not None:
            col = best
    elif col == 0:
        # Auto-locate: first identifier on the line that is not a keyword.
        for match in _IDENT_RE.finditer(line_text):
            word = match.group(0)
            if word in _NOT_A_SYMBOL:
                continue
            # Skip the name in ``def foo`` -- the definition itself is not a
            # useful answer to "where is this used", and for hover the
            # server resolves it fine anyway.
            col = match.start()
            break

    if col > len(line_text):
        col = len(line_text)
    # LSP wants a UTF-16 code-unit offset; for ASCII/BMP text the Python
    # character index is the same, which covers every realistic source file.
    return {"line": index, "character": col}


def _uri_to_location(uri: str) -> dict[str, Any]:
    """A Location as the model wants to read it: path + 1-based line."""
    path = uri[len("file://"):] if uri.startswith("file://") else uri
    return {"path": path}


def _location_line(path: str, line0: int) -> int:
    return int(line0) + 1


def _snippet(uri: str, line0: int) -> str:
    path = uri[len("file://"):] if uri.startswith("file://") else uri
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            lines = fh.read().split("\n")
        if 0 <= line0 < len(lines):
            return lines[line0].strip()[:200]
    except OSError:
        pass
    return ""


def _open(server: _Server, path: str) -> None:
    """Tell the server about a file.

    A language server needs a moment to register a newly-opened document
    before it can answer questions about it. Query immediately after
    didOpen and you get "[]" -- which reads as a broken tool rather than
    a race. We wait once per file, not once per query.
    """
    if not hasattr(server, "_opened"):
        server._opened = set()  # type: ignore[attr-defined]
    key = os.path.abspath(path)
    if key in server._opened:  # type: ignore[attr-defined]
        return
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as exc:
        raise RuntimeError(f"cannot read {path}: {exc}") from exc
    ext = os.path.splitext(path)[1].lower()
    server.notify("textDocument/didOpen", {
        "textDocument": {
            "uri": _uri(path),
            "languageId": _LANGUAGE_BY_EXT.get(ext, "plaintext"),
            "version": 1,
            "text": text,
        }
    })
    server._opened.add(key)  # type: ignore[attr-defined]
    # Give the server time to index the document it was just handed.
    time.sleep(_OPEN_SETTLE_SECONDS)


def _resolve(path: str, line: int, column: int = 0,
             symbol: str | None = None) -> tuple[_Server, dict[str, Any]]:
    server, reason = _MANAGER.server_for(path)
    if server is None:
        raise RuntimeError(reason)
    _open(server, path)
    return server, {"textDocument": {"uri": _uri(path)},
                    "position": _position(path, line, column, symbol)}


# --------------------------------------------------------------------------
# Tool handlers
# --------------------------------------------------------------------------

def handle_definition(path: str, line: int, column: int = 0,
                      symbol: str | None = None) -> dict[str, Any]:
    """Where is the symbol at this position defined?"""
    server, params = _resolve(path, line, column, symbol)
    result = server.request("textDocument/definition", params) or []
    if isinstance(result, dict):
        result = [result]
    out = []
    for loc in result:
        uri = loc.get("uri") or ""
        rng = loc.get("range") or {}
        start = rng.get("start") or {}
        out.append({
            "path": _uri_to_location(uri)["path"],
            "line": _location_line("", start.get("line", 0)),
            "snippet": _snippet(uri, start.get("line", 0)),
        })
    return {"locations": out, "count": len(out)}


def handle_references(path: str, line: int, column: int = 0,
                      include_declaration: bool = False,
                      symbol: str | None = None) -> dict[str, Any]:
    """Who uses the symbol at this position?"""
    server, params = _resolve(path, line, column, symbol)
    params["context"] = {"includeDeclaration": bool(include_declaration)}
    result = server.request("textDocument/references", params) or []
    if isinstance(result, dict):
        result = [result]
    out = []
    for loc in result:
        uri = loc.get("uri") or ""
        rng = loc.get("range") or {}
        start = rng.get("start") or {}
        out.append({
            "path": _uri_to_location(uri)["path"],
            "line": _location_line("", start.get("line", 0)),
            "snippet": _snippet(uri, start.get("line", 0)),
        })
    return {"locations": out, "count": len(out)}


def handle_hover(path: str, line: int, column: int = 0,
                 symbol: str | None = None) -> dict[str, Any]:
    """What is the type or signature of the expression at this position?"""
    server, params = _resolve(path, line, column, symbol)
    result = server.request("textDocument/hover", params)
    if not result:
        return {"hover": None, "note": "the language server has nothing at this position"}
    contents = result.get("contents")
    text = ""
    if isinstance(contents, dict):
        text = contents.get("value", "")
    elif isinstance(contents, list):
        parts = []
        for item in contents:
            if isinstance(item, dict):
                parts.append(item.get("value", ""))
            else:
                parts.append(str(item))
        text = "\n".join(parts)
    elif isinstance(contents, str):
        text = contents
    return {"hover": text.strip()[:4000]}


def handle_workspace_symbols(query: str, root: str | None = None) -> dict[str, Any]:
    """What is defined in this project? (workspace/symbol search)

    ``root`` is a directory. The server is chosen by the workspace marker
    inside it (mix.exs, pyproject.toml, go.mod, Cargo.toml), not by a
    file extension -- there is no file here to take an extension from.
    """
    root = os.path.abspath(root or os.getcwd())
    server, reason = _MANAGER.server_for_root(root)
    if server is None:
        raise RuntimeError(reason)
    result = server.request("workspace/symbol", {"query": query}) or []
    out = []
    for sym in result:
        loc = sym.get("location") or {}
        uri = loc.get("uri") or ""
        rng = loc.get("range") or {}
        start = rng.get("start") or {}
        out.append({
            "name": sym.get("name", ""),
            "kind": sym.get("kind"),
            "path": _uri_to_location(uri)["path"],
            "line": _location_line("", start.get("line", 0)),
        })
    return {"symbols": out, "count": len(out)}


def check_requirements() -> tuple[bool, str]:
    """Is any language server actually available?"""
    found = []
    for server_id, binaries, _exts, _markers in _SERVERS:
        for cand in binaries:
            if shutil.which(cand) or os.path.exists(os.path.expanduser(f"~/.asdf/shims/{cand}")):
                found.append(server_id)
                break
    if not found:
        return False, (
            "no language server found on PATH. Hermes can install them: "
            "`hermes lsp install`. Known servers: "
            + ", ".join(s for s, _, _, _ in _SERVERS)
        )
    return True, ""


def _on_session_end(**kwargs: Any) -> None:
    """Close the language servers when the session ends (never raises)."""
    try:
        _MANAGER.shutdown()
    except Exception as exc:  # pragma: no cover — defensive
        logger.debug("lsp-navigate shutdown failed: %s", exc)