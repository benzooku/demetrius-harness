# The `[SILENT]` silent-suppression gotcha

The Hermes cron silent-suppression rule only suppresses the literal
token `[SILENT]`. Anything else — including one-word model failures
like `"neo"`, `"yes"`, `"ok"`, a single emoji, or an empty-looking
but non-empty string — is treated as a valid response and delivered
verbatim to the `deliver` channel.

## Symptom

A cron job shows `last_status: ok` with a normal-duration run
(5–30s), but the delivered Discord/Telegram message is a single
nonsense token that has nothing to do with the prompt. The cron
output `.md` file under `~/.hermes/cron/output/<job_id>/` shows the
prompt verbatim and a one-line "## Response" section containing
exactly that nonsense token.

## Reproduction (2026-08-31)

Job `6044434eb761` (`minimax-next-model-watch`):

- Schedule: `0 9 * * 1` (Monday 09:00 local)
- Prompt: extensive, told the agent to web-search for M4 news and
  emit `[SILENT]` if nothing concrete had changed
- Run time: 2026-08-31 09:00:17 → 09:00:25 (~8s, exit_code 0)
- Agent response: literally `neo`
- Discord delivery: `neo`

The agent never made a single tool call (no `web_search`, no
`web_extract`, no continuity read). It just emitted the token and
returned.

## Why it happens

The silent-suppression check is a token-equality check on the
literal string `[SILENT]`. The LLM is supposed to detect "nothing
new to report" and reply with `[SILENT]`. When the model
degenerate-outputs (early-stop token collision, sampling glitch,
truncation in tokenizer preprocessing, etc.), the response is
short, non-empty, and not `[SILENT]` — so it passes the gate and
gets delivered.

This is different from a real cron failure: `last_status` is `ok`,
no error block in the output `.md`, the scheduler is happy. The
artifact is purely in the delivered channel.

## Three fixes, pick one or combine

1. **Encode a length cap in the cron prompt itself.** Most robust.
   Example prompt rule:
   > "If your final response is fewer than 20 characters AND it is
   > not `[SILENT]`, treat it as a degenerate output, re-think, and
   > either produce the full report or reply `[SILENT]`."
   This pushes the guard to the side that controls the response
   (the LLM). Costs zero scheduler-side code.

2. **Wrapper script post-process.** Add a wrapper script that
   captures the agent's stdout and gates on length:
   ```bash
   agent_response=$(...)
   if [ "${#agent_response}" -lt 20 ] && [ "$agent_response" != "[SILENT]" ]; then
       exit 0
   fi
   echo "$agent_response"
   ```
   Trades LLM tokens for a deterministic guard. Use when you can
   change the wrapper script but not the prompt (or want a
   belt-and-suspenders layer).

3. **Tighten the check in `scheduler.py`.** Out of scope for prompt
   authors; flag it to the user. The check is a one-liner — replace
   `response.strip() == "[SILENT]"` with
   `response.strip() == "[SILENT]" or len(response.strip()) < 20`.
   Worth doing if the same job keeps misbehaving across multiple
   weeks, or if you have many agent-mode crons and don't want to
   patch each prompt individually.

## How to spot this on existing jobs

```bash
# Find runs that finished fast (<15s) and produced tiny responses
for md in $(ls -t ~/.hermes/cron/output/*/*.md | head -50); do
    size=$(wc -c < "$md")
    if [ "$size" -lt 3500 ]; then  # ~prompt + a few chars of response
        echo "SUSPECT: $md ($size bytes)"
    fi
done
```

The threshold depends on prompt length. For the
`minimax-next-model-watch` prompt (~3.2 KB), a healthy "no news"
run produces a `.md` around 3200 bytes (prompt only, `[SILENT]`
suppressed from the response block). The `neo` run was the same
~3.2 KB — the response block was exactly four bytes. Tune the
threshold per-job.

## What NOT to do

- Don't assume the model meant something. `"neo"` is not a code name,
  a hint, or a leak. It's a degenerate-output token.
- Don't add a retry-on-degenerate-output rule to the prompt unless
  you've actually seen this fail twice on the same job — a single
  occurrence is one bad sample, not a pattern.
- Don't silence the agent by tightening the silent-suppression check
  globally and then wondering why legitimate short replies (a single
  link, a stock ticker) also stop being delivered. The cap is
  job-specific for a reason.
