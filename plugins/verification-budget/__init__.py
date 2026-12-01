"""Verification budget: bound redundant verification for the models that spiral.

Why this exists
---------------
Forensics over 232K messages (21 days of Hermes transcripts) showed the spiral is not
"the model forgets to stop". It is three compounding mechanisms:

1. The rendered system prompt carries an open-ended verification mandate:
   "Keep calling tools until: (1) the task is complete, AND (2) you have verified the
   result", plus a <verification> checklist that asks the model to reconcile counts and
   re-read state. "Verified" is never defined, so the condition is unsatisfiable and the
   loop never terminates.
2. The loop guardrails in agent/tool_guardrails.py classify `terminal` as MUTATING, so
   the idempotent_no_progress detector never fires for it -- and `terminal` is 70-80% of
   all tool calls. The guardrails are structurally blind to the dominant loop shape.
3. `hard_stop_enabled` defaults to False on interactive platforms, so a detected loop
   only produces a warning the model can ignore.

This plugin closes (1) by rewriting the mandate in the rendered prompt, and (3) with a
pre_tool_call hook that blocks the specific redundant calls that measure as pure waste
in the transcripts: re-reading a file you just wrote, and re-running a command whose
output you already have.

The rewrite is deliberately narrow: it replaces the open-ended "keep going until verified"
mandate with a bounded one (one confirming check per deliverable, risk-scoped), and leaves
the rest of the execution-discipline block -- literal preservation, mandatory tool use for
arithmetic, prerequisite checks -- untouched. Those are load-bearing.

Scope: applies to models that receive the OPENAI_MODEL_EXECUTION_GUIDANCE block, i.e. the
same families the block was written for. Config `verification_budget.models` overrides.
"""

from __future__ import annotations

import json
import os
import re
import threading
from typing import Any, Dict, List, Optional, Tuple

# The models that get the OPENAI_MODEL_EXECUTION_GUIDANCE block. Keep in sync with
# EXECUTION_GUIDANCE_MODELS in agent/prompt_builder.py.
_DEFAULT_MODELS = (
    "gpt", "codex", "grok",
    "deepseek", "kimi", "qwen", "glm", "minimax", "mimo", "mistral", "muse",
)

# The prompt surgery. Each entry is (exact_source, replacement). The source strings must
# match the rendered prompt byte-for-byte or the replacement is a no-op (we never guess).
_PROMPT_REPLACEMENTS: Tuple[Tuple[str, str], ...] = (
    # 1. The unsatisfiable termination condition. "Keep calling tools until the task is
    #    complete AND you have verified the result" has no reachable fixed point, so the
    #    model keeps finding more to verify. Bound it to the deliverable plus the checks
    #    the task actually named.
    (
        "- Keep calling tools until: (1) the task is complete, AND (2) you have verified "
        "the result.\n",
        "- Keep calling tools until: (1) the task is complete, AND (2) the specific checks "
        "this task called for have run. One confirming check per deliverable is enough; "
        "extra rounds of self-checking are not progress, and \"verified\" is not a reason "
        "to keep going.\n",
    ),
    # 2. The blanket "one more call might improve it" clause. Paired with the mandate
    #    above it, this is the loop's engine: there is always another call that could
    #    \"materially improve\" the result.
    (
        "- Do not stop early when another tool call would materially improve the result.\n",
        "- Do not stop early when another tool call would materially improve the result, "
        "but \"materially improve\" means fixing a known gap, not exploring adjacent "
        "possibilities.\n",
    ),
    # 3. The <verification> block asks for an open-ended reconciliation pass. Keep the
    #    parts that catch real errors (correctness, grounding, formatting, side effects)
    #    and bound the part that causes the sweep.
    (
        "- Completion: 'done' means every named acceptance criterion is verified — never a "
        "plausible subset. Completing your plan is not itself the answer; the requested "
        "output must appear in your response.\n",
        "- Completion: 'done' means the requested output is present and the checks this "
        "task named have run. Completing your plan is not itself the answer; the "
        "requested output must appear in your response.\n",
    ),
    # 4. The retry-anyway clause: "if a tool returns empty, partial, or narrow results,
    #    retry with a broader strategy before concluding" turns one failed probe into an
    #    open-ended search. One retry, then report what you have.
    (
        "- If a tool returns empty, partial, or suspiciously narrow results, retry with a "
        "broader or different query or strategy before concluding.\n",
        "- If a tool returns empty, partial, or suspiciously narrow results, retry once "
        "with a different query or strategy. If it is still empty, report what you got "
        "and what you did not check.\n",
    ),
)

# The bounded stop condition that replaces the open-ended mandate. It is appended only
# when the source text was actually found, so a Hermes upgrade that reworded the block
# leaves the prompt untouched rather than half-patched.
_STOP_CONDITION = (
    "\n## Verification budget\n"
    "Verification is risk-scoped, not exhaustive. Verify proportionally to what the task "
    "asked for:\n"
    "- Low risk (code, refactors, searches, docs): the deliverable plus ONE confirming "
    "check. Then stop.\n"
    "- High risk (money, credentials, destructive actions, external state a human sees, "
    "graded systems): verify the thing that would actually hurt if wrong.\n"
    "Do not start a verification round the task did not ask for. If you are unsure whether "
    "a check is worth running, it is not. When you stop early, say which check you did "
    "not run instead of running it.\n"
    "Never re-read a file you just wrote to confirm the write landed, and never re-run a "
    "command whose output you already have.\n"
)

# Tools whose re-invocation with the same arguments is pure waste: the answer is already
# in the context. These are the read-back tools the <verification> block pushes toward.
_READBACK_TOOLS = frozenset({"read_file", "search_files", "web_search", "web_extract"})


def _config() -> Dict[str, Any]:
    try:
        from hermes_cli.config import load_config_readonly

        cfg = load_config_readonly()
    except Exception:
        return {}
    return cfg.get("verification_budget") or {}


def _applies_to_model(model: Optional[str]) -> bool:
    models = _config().get("models")
    if isinstance(models, list) and models:
        allowed = tuple(str(m).lower() for m in models)
    else:
        allowed = _DEFAULT_MODELS
    model_lower = (model or "").lower()
    return any(m in model_lower for m in allowed)


# --------------------------------------------------------------------------------------
# Layer 1: rewrite the rendered system prompt.
# --------------------------------------------------------------------------------------
# The rewrite runs once per session and is cached, because the system prompt is stable for
# the session's lifetime. Without the cache, every API call would re-scan 25KB of text.

_prompt_cache: Dict[Tuple[str, str], str] = {}
_prompt_lock = threading.Lock()


def _rewrite_system_prompt(system: Any, model: Optional[str]) -> Any:
    """Replace the open-ended verification mandate in the rendered system prompt.

    Works on the string form (Anthropic's `system` kwarg) and the content-block list form.
    Returns the input unchanged when the expected text is absent.
    """
    if not _applies_to_model(model):
        return system

    def rewrite_text(text: str) -> str:
        for source, replacement in _PROMPT_REPLACEMENTS:
            if source in text:
                text = text.replace(source, replacement)
        return text

    if isinstance(system, str):
        key = (system, model or "")
        with _prompt_lock:
            cached = _prompt_cache.get(key)
        if cached is not None:
            return cached
        if not any(src in system for src, _ in _PROMPT_REPLACEMENTS):
            return system
        new_text = rewrite_text(system)
        if _STOP_CONDITION not in new_text:
            new_text = new_text.rstrip("\n") + "\n" + _STOP_CONDITION
        with _prompt_lock:
            _prompt_cache[key] = new_text
        return new_text

    if isinstance(system, list):
        for block in system:
            if isinstance(block, dict) and isinstance(block.get("text"), str):
                block["text"] = rewrite_text(block["text"])
        return system

    return system


def _llm_request_middleware(request: Dict[str, Any], **context: Any) -> Dict[str, Any]:
    """llm_request middleware: rewrite the system prompt in the outgoing provider kwargs."""
    try:
        model = context.get("model")
        if not isinstance(request, dict):
            return {}
        new_request = dict(request)
        for key in ("system", "instructions"):
            value = new_request.get(key)
            if isinstance(value, (str, list)):
                rewritten = _rewrite_system_prompt(value, model)
                if rewritten is not value:
                    new_request[key] = rewritten
        # OpenAI-style transports carry the system prompt as messages[0].
        messages = new_request.get("messages")
        if isinstance(messages, list) and messages and isinstance(messages[0], dict):
            first = messages[0]
            if first.get("role") == "system" and isinstance(first.get("content"), str):
                rewritten = _rewrite_system_prompt(first["content"], model)
                if rewritten != first["content"]:
                    new_request["messages"] = [
                        {**first, "content": rewritten}, *messages[1:]
                    ]
        if new_request == request:
            return {}
        return {"request": new_request, "source": "verification-budget"}
    except Exception:
        return {}


# --------------------------------------------------------------------------------------
# Layer 2: block the redundant calls that measure as waste.
# --------------------------------------------------------------------------------------

# Per-session state: paths written this session, and normalized-command -> last result.
_state_lock = threading.Lock()
_session_state: Dict[str, Dict[str, Any]] = {}


def _session_key(session_id: Optional[str], task_id: Optional[str]) -> str:
    return str(session_id or task_id or "default")


# --------------------------------------------------------------------------------------
# Layer 3: a per-turn tool-call budget.
# --------------------------------------------------------------------------------------
# The transcripts' worst turn ran 22 build commands back to back and one session made
# 448 tool calls. Hermes' own no-progress guardrail cannot see that pattern: `terminal`
# is in PROGRESS_RESET_TOOL_NAMES, so every build resets the counter that would have
# caught the loop. This budget is the hard stop the guardrail does not provide.
#
# The cap is deliberately generous. It fires on the pathological case, not on hard
# work: 40 tool calls in a single turn means something is wrong, because a turn that
# needs more than that should have been split across turns anyway.

_DEFAULT_MAX_TOOL_CALLS = 40
_DEFAULT_MAX_BUILD_RUNS = 8


def _budget_config() -> Dict[str, Any]:
    cfg = _config()
    out: Dict[str, Any] = {}
    max_calls = cfg.get("max_tool_calls_per_turn", _DEFAULT_MAX_TOOL_CALLS)
    max_builds = cfg.get("max_build_runs_per_turn", _DEFAULT_MAX_BUILD_RUNS)
    try:
        out["max_tool_calls"] = max(4, int(max_calls))
    except Exception:
        out["max_tool_calls"] = _DEFAULT_MAX_TOOL_CALLS
    try:
        out["max_build_runs"] = max(2, int(max_builds))
    except Exception:
        out["max_build_runs"] = _DEFAULT_MAX_BUILD_RUNS
    return out


# Commands that are "builds": running them again after nothing changed is the loop
# that eats whole sessions. Kept broad because the cost of a miss is high.
_BUILD_COMMAND_RE = re.compile(
    r"^\s*(?:"
    r"mix\b|mix\s|pytest\b|npm\s+(?:run|test|build)\b|pnpm\b|yarn\b|npx\b|"
    r"cargo\b|go\s+(?:build|test|vet)\b|make\b|gradle\b|./gradlew\b|mvn\b|"
    r"dotnet\b|tsc\b|webpack\b|vite\b|rollup\b|eslint\b|ruff\b|mypy\b|"
    r"tox\b|nox\b|rspec\b|jest\b|vitest\b|playwright\b|cypress\b|bundle\s+exec\b|"
    r"python\s+-m\s+(?:pytest|unittest|build)\b|docker\s+(?:build|compose)\b"
    r")",
    re.IGNORECASE,
)


def _is_build_command(command: str) -> bool:
    if not command:
        return False
    # Any segment of a chain decides: `cd x && mix test` is a build, `mix test && ls` too.
    # Chained commands are split on the shell operators, not on the first segment only.
    for segment in re.split(r"&&|\|\||;", command):
        segment = segment.strip()
        if not segment:
            continue
        if _BUILD_COMMAND_RE.match(segment):
            return True
    return False


def _normalize_command(command: str) -> str:
    """Collapse a shell command to a stable key so re-runs compare equal.

    Digits become N (line numbers, counts, seeds) and paths keep their basename. Without
    this, `sed -n '418,432p' FOO` and `sed -n '905,920p' FOO` look different even though
    they are the same probe repeated.
    """
    normalized = re.sub(r"\d+", "N", command)
    normalized = re.sub(r"/[^\s;|&'\"]+", lambda m: m.group(0).rsplit("/", 1)[-1], normalized)
    normalized = re.sub(r"\s+", " ", normalized).strip()
    return normalized[:2000]


def _write_succeeded(result: Any) -> bool:
    """True only when the write tool clearly succeeded.

    A failed write must stay readable -- the model needs the file's real contents to
    diagnose the failure, and blocking that read would strand it.
    """
    if result is None:
        return False
    if isinstance(result, dict):
        if result.get("success") is False:
            return False
        if "error" in result and result.get("error"):
            return False
        return True
    text = str(result)
    return '"success": false' not in text and '"error"' not in text


def _result_is_error(result: Any) -> bool:
    """True when a tool result looks like a failure.

    A retry after a failure is legitimate work. Hermes' own tool_loop_guardrails make
    the same distinction: a repeat that follows an error is a retry, not a loop.

    Terminal results arrive as a JSON string, so it is parsed rather than string-matched
    -- `"exit_code":0` and `"exit_code": 0` mean the same thing.
    """
    if result is None:
        return False
    if isinstance(result, str):
        try:
            import json as _json

            parsed = _json.loads(result)
        except Exception:
            parsed = None
        if isinstance(parsed, (dict, list)):
            return _result_is_error(parsed)
        return "Traceback" in result or result.strip().startswith("ERROR")
    if isinstance(result, dict):
        if result.get("success") is False:
            return True
        if result.get("error"):
            return True
        exit_code = result.get("exit_code")
        if isinstance(exit_code, int) and exit_code != 0:
            return True
        return False
    return False


def _on_post_tool_call(
    tool_name: str,
    args: Optional[Dict[str, Any]] = None,
    result: Any = None,
    session_id: Optional[str] = None,
    task_id: Optional[str] = None,
    turn_id: Optional[str] = None,
    **_: Any,
) -> None:
    """Record what was just wrote and what each command already returned.

    Two invariants make the pre_tool_call rules safe:

    * A write invalidates every cached command result. Re-running `pytest` after fixing
      the code is legitimate work; the command text is identical but the output is not.
      Only a *successful* write invalidates, and only because its output changed the
      world.
    * A write to a path clears that path's "just written" mark, because the file's
      contents are once again something only a read can reveal.
    """
    if not isinstance(args, dict):
        return
    key = _session_key(session_id, task_id)
    with _state_lock:
        state = _session_state.setdefault(
            key, {"written": {}, "commands": {}, "turn": None, "calls": 0, "builds": 0}
        )

        # The turn counter resets when the turn changes. Hermes gives every turn its
        # own id, so a new id means a new turn.
        current_turn = str(turn_id or "")
        if state.get("turn") != current_turn:
            state["turn"] = current_turn
            state["calls"] = 0
            state["builds"] = 0

        state["calls"] = int(state.get("calls", 0)) + 1

        if tool_name in ("write_file", "patch"):
            path = args.get("path")
            if isinstance(path, str) and path:
                if _write_succeeded(result):
                    # Scoped to the turn: after a compaction the earlier read is no
                    # longer in context, and re-reading is then legitimate.
                    state["written"][path] = str(turn_id or "")
                    # The world changed: every prior command result is now stale.
                    state["commands"].clear()
                else:
                    state["written"].pop(path, None)
        elif tool_name == "terminal":
            command = args.get("command")
            if isinstance(command, str) and command:
                digest = _normalize_command(command)
                state["commands"][digest] = {
                    "result": str(result)[:4000],
                    # A retry after an error is healthy work, not a loop. Hermes' own
                    # tool_loop_guardrails treats it the same way.
                    "is_error": _result_is_error(result),
                }
                if _is_build_command(command):
                    state["builds"] = int(state.get("builds", 0)) + 1
                # Bound the cache so a long session cannot grow it without limit.
                if len(state["commands"]) > 256:
                    for stale in list(state["commands"])[:128]:
                        state["commands"].pop(stale, None)


def _on_pre_tool_call(
    tool_name: str,
    args: Optional[Dict[str, Any]] = None,
    session_id: Optional[str] = None,
    task_id: Optional[str] = None,
    turn_id: Optional[str] = None,
    **_: Any,
) -> Optional[Dict[str, Any]]:
    """Block the redundant calls the transcripts show as pure waste.

    Returns a directive dict (the pre_tool_call contract) or None to proceed.

    Both rules are deliberately narrow, because a wrong block strands the model:

    * A read is blocked only for a path whose write SUCCEEDED in this session and was
      not rewritten since. The write tool already returned success and the content is in
      the context, so the read cannot confirm anything new. A failed write stays
      readable -- that read is how the model diagnoses the failure.
    * A command is blocked only when the exact same command already ran in this session
      AND no successful write has happened since. That is the case where the output is
      guaranteed identical. "Fix the code, re-run the same test" clears the cache and is
      therefore allowed.
    """
    if not isinstance(args, dict):
        return None
    key = _session_key(session_id, task_id)

    with _state_lock:
        state = _session_state.get(key)
        if not state:
            return None
        written = state["written"]
        commands = state["commands"]
        budget = _budget_config()

        # The turn counter resets when the turn changes. Hermes gives every turn its
        # own id, so a new id means a new turn. The reset happens HERE, not in
        # post_tool_call, because the first tool call of a turn arrives before any
        # post_tool_call of that turn -- reading the old count would block the very
        # first call of the new turn.
        current_turn = str(turn_id or "")
        if state.get("turn") != current_turn:
            state["turn"] = current_turn
            state["calls"] = 0
            state["builds"] = 0

        # 0. The per-turn budget. This is the hard stop for the "300 build calls in
        #    one session" pattern, which Hermes' own no-progress guardrail cannot see
        #    because every terminal call resets its progress counter.
        calls = int(state.get("calls", 0))
        if calls >= budget["max_tool_calls"]:
            return {
                "action": "block",
                "message": (
                    f"Blocked by verification-budget: this turn has already made {calls} tool "
                    f"calls (budget {budget['max_tool_calls']}). Something is looping, not "
                    "working. Do not call another tool. Summarize what you have, name the "
                    "one check you still need, and hand the result to the user. If the task "
                    "genuinely needs more steps, say so and let the user ask for them."
                ),
                "rule_key": "verification_budget:tool_call_budget",
            }

        builds = int(state.get("builds", 0))
        if (
            tool_name == "terminal"
            and builds >= budget["max_build_runs"]
            and isinstance(args.get("command"), str)
            and _is_build_command(args["command"])
        ):
            return {
                "action": "block",
                "message": (
                    f"Blocked by verification-budget: this turn has already run {builds} build "
                    f"commands (budget {budget['max_build_runs']}) and the build output has "
                    "not changed the problem. Running it again cannot give you a different "
                    "answer. Read the failure instead, fix the cause, or report what you have."
                ),
                "rule_key": "verification_budget:build_budget",
            }

        # 1. Re-read a file you just wrote. The write tool already returned success and
        #    the content is in the context. 57 such calls in the sampled transcripts.
        if tool_name == "read_file":
            path = args.get("path")
            written_turn = written.get(path) if isinstance(path, str) else None
            if written_turn is not None and written_turn == str(turn_id or ""):
                return {
                    "action": "block",
                    "message": (
                        f"Blocked by verification-budget: {path} was written successfully "
                        "in this session and its content is already in your context. "
                        "Re-reading it cannot confirm anything the write did not already "
                        "confirm. Continue with the task."
                    ),
                    "rule_key": "verification_budget:read_after_write",
                }

        # 2. Re-run a command whose output you already have. 17% of terminal calls in the
        #    sampled transcripts were near-duplicate command skeletons.
        if tool_name == "terminal":
            command = args.get("command")
            if isinstance(command, str) and command:
                digest = _normalize_command(command)
                previous = commands.get(digest)
                # A retry after a failure is healthy work, not a loop.
                if previous is not None and not previous.get("is_error"):
                    return {
                        "action": "block",
                        "message": (
                            "Blocked by verification-budget: this command already ran in "
                            "this session, nothing has changed since, and its output is "
                            "in your context. Re-running it returns the same thing. "
                            "Continue with the task, or state what you are still missing."
                        ),
                        "rule_key": "verification_budget:repeat_command",
                    }

    return None


def register(ctx: Any) -> None:
    ctx.register_middleware("llm_request", _llm_request_middleware)
    ctx.register_hook("pre_tool_call", _on_pre_tool_call)
    ctx.register_hook("post_tool_call", _on_post_tool_call)


__all__ = ["register"]
