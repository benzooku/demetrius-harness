"""MiniMax Token Plan quota 429 -> terminal billing classification.

WHY THIS EXISTS
---------------
MiniMax answers a spent Token Plan with HTTP 429 and this body::

    {'type': 'error', 'error': {'type': 'rate_limit_error',
     'message': 'Token Plan usage limit reached: Upgrade your Token Plan or
                  purchase Credits for more usage. (2056)'}}

That is a HARD plan wall, not throttling. But Hermes' built-in classifier sees
the ``rate_limit_error`` type string and lands on ``FailoverReason.rate_limit``
— retryable, with credential rotation. The measured consequence on this host
(2026-10-26): every quota-wall call retried 3x with backoff, and each retry
re-sent the FULL prompt prefix (up to 290K cached tokens on a long session)
for a request that can never succeed until the 5-hour window reopens.

The built-in classifier already has the right rule for this shape
(``agent/error_classifier.py``): a usage/quota wall is billing UNLESS the body
carries an explicit rate-limit phrase or a reset signal. MiniMax's body says
"usage limit reached" but its envelope says "rate_limit_error", so the
explicit-rate-limit check wins and the quota wall is misread as throttling.

This plugin runs the ``transform_api_error_classification`` hook (fires BEFORE
the built-in classifier) and re-labels that one shape as ``billing``:
non-retryable, no credential rotation, no fallback burn. A real per-minute
throttle ("rate limit exceeded", a ``retry_after``/reset field) is left alone
and still gets the normal backoff path.

WHY A PLUGIN AND NOT A CORE PATCH
---------------------------------
Lives in ``~/.hermes/plugins/`` (user plugin dir), OUTSIDE the ``hermes-agent``
git checkout, so ``hermes update`` cannot clobber it. A core patch to
``agent/error_classifier.py`` would be reverted by the next update, and the
same checkout is shared by every surface (gateway, cron workers, desktop).
"""

from __future__ import annotations

import logging
from typing import Any

logger = logging.getLogger(__name__)

# MiniMax Anthropic-compatible endpoints.
_MINIMAX_HOSTS = ("api.minimax.io", "api.minimaxi.com")

# Model families served by the Token Plan.
_MINIMAX_MODEL_MARKERS = ("minimax-m3", "minimax-m2")

# Substrings that identify the spent-plan wall. All must be present for a
# match — "usage limit" alone is too broad (it also appears in throttle copy).
_QUOTA_MARKERS = (
    "token plan usage limit",
    "token plan",
)

# Phrases that mean the provider is genuinely throttling and the request
# would succeed on retry. Presence of any of these keeps the request on the
# built-in rate_limit path.
_THROTTLE_MARKERS = (
    "try again",
    "retry after",
    "resets in",
    "resets at",
    "reset in",
    "available in",
    "requests remaining",
    "tpm",
    "rpm",
)


def _body_text(error_body: Any, error_message: str) -> str:
    """Flatten the error body + message into one lowercase haystack."""
    chunks = [str(error_message or "")]
    if isinstance(error_body, dict):
        chunks.append(str(error_body))
        # Anthropic-style envelopes nest the real message under error/error.
        for key in ("error", "message", "detail"):
            nested = error_body.get(key)
            if isinstance(nested, dict):
                chunks.append(str(nested))
                inner = nested.get("message")
                if inner:
                    chunks.append(str(inner))
            elif nested:
                chunks.append(str(nested))
    return " ".join(chunks).lower()


def _on_transform_api_error_classification(**context: Any) -> dict[str, Any] | None:
    """Re-label MiniMax's spent-plan 429 as billing (terminal, no retry)."""
    try:
        provider = str(context.get("provider") or "").lower()
        model = str(context.get("model") or "").lower()
        haystack = _body_text(context.get("error_body"), context.get("error_message"))

        # The hook payload carries no base_url, so identify the vendor by the
        # provider slug (and the model family as a secondary confirmation).
        if "minimax" not in provider:
            return None
        if model and not any(marker in model for marker in _MINIMAX_MODEL_MARKERS):
            return None
        if not any(marker in haystack for marker in _QUOTA_MARKERS):
            return None
        # A genuine throttle keeps its reset signal — never downgrade that.
        if any(marker in haystack for marker in _THROTTLE_MARKERS):
            return None

        logger.warning(
            "minimax-quota-429: Token Plan quota wall detected — classifying as "
            "billing (terminal, no retry, no credential rotation)",
        )
        return {
            "reason": "billing",
            "retryable": False,
            "should_fallback": False,
            "should_rotate_credential": False,
            "message": (
                "MiniMax Token Plan quota exhausted for the current window. "
                "Retrying would only re-send the cached prompt prefix, so this "
                "turn ends here. Upgrade the Token Plan or wait for the "
                "rolling window to reopen."
            ),
        }
    except Exception as exc:  # noqa: BLE001 — never break the error path
        logger.warning("minimax-quota-429: classification failed, declining: %r", exc)
        return None


def register(ctx) -> None:
    """Register the error-classification transform with the plugin manager."""
    ctx.register_hook("transform_api_error_classification", _on_transform_api_error_classification)
