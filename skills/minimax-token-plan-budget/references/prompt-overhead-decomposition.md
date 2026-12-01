# Decomposing per-call prompt overhead

How to find out what a single API request costs before optimizing, and what each
lever is actually worth. Everything here was measured on this host against a
live request dump.

## 1. Get a real request body

Hermes writes the outgoing payload when dumping is on:

```
~/.hermes/sessions/request_dump_<session>_<timestamp>.json
```

Shape:

```json
{"request": {"body": {"system": "...", "tools": [ ... ], "messages": [ ... ] }}}
```

`system` may be a string or a list of content blocks — normalize before
measuring:

```python
sysp = b["system"]
if isinstance(sysp, list):
    sysp = "".join(x.get("text", "") for x in sysp if isinstance(x, dict))
```

## 2. Split the request into fixed vs growing

```python
tools_chars = sum(len(json.dumps(t)) for t in b["tools"])
fixed_chars = len(sysp) + tools_chars
fixed_tok   = fixed_chars // 4          # ~4 chars/token for JSON+English mix
```

Everything in `messages` is the growing part and is re-sent every call.

**Read the ratio before choosing a fix.** If fixed overhead is 15% of the bill,
trimming it is second-order; if it is 60%, it is the whole problem. On this host
it was 15% — so the context-size lever came first, and the prompt levers were
held back as the user's call.

## 3. Break the fixed cost down by toolset

```python
import collections, model_tools
from tools.registry import registry

def toolset_of(name):
    try:    return model_tools.get_toolset_for_tool(name)
    except Exception: return "?"

agg, cnt = collections.Counter(), collections.Counter()
for t in b["tools"]:
    ts = toolset_of(t["name"])
    agg[ts] += len(json.dumps(t)); cnt[ts] += 1
for ts, ch in agg.most_common():
    print(f"{ts:<18} {cnt[ts]:>3} tools {ch:>7,} chars  {100*ch/sum(agg.values()):>4.1f}%")
```

`tool_search` is a deferred-catalog tool: it can reach 151 extra tools by name
rather than shipping their schemas. Preferring it over enabling the underlying
toolsets trades a lookup for schema bytes — worth it when the toolset is rarely
needed.

## 4. Measure the skill index

The index is names + descriptions of every enabled skill, emitted into the
system prompt on every call.

```python
import agent.prompt_builder as pb
from pathlib import Path
idx = pb._build_skills_system_prompt_inner(Path('~/.hermes/skills'), [], None, None, None)
print(len(idx), "chars")
```

To find which skills are dead weight, cross-reference the index against actual
usage — parse `skill_view` calls out of `messages.tool_calls` in `state.db`:

```sql
select tool_calls from messages where tool_calls is not null;
```

then count `json.loads(call)["function"]["name"] == "skill_view"` and read its
`name` argument. Skills with zero hits are candidates for disable — but disabling
also blocks `skill_view`, so confirm with the user before removing capability.

## 5. Size each lever before proposing it

| lever | how to size it | measured here |
|---|---|---|
| disable a skill | description chars removed from index | 60% of index is never-loaded skills |
| demote categories | build index with the category set passed in | 17,344 -> 13,905 chars |
| trim a toolset | sum of that toolset's schema chars | kanban = 25,973 chars |
| auto-load a skill | body file size / 4 | 1,648 tokens/call for every session |

Building the demoted index for a size estimate:

```python
import agent.prompt_builder as pb
from pathlib import Path
CATS = ("apple","communication","cooking","creative","email","finance","gaming",
        "gifs","health","media","music","note-taking","productivity","shopping",
        "smart-home","social-media","travel","yuanbao")
full = pb._build_skills_system_prompt_inner(Path('~/.hermes/skills'), [], None, None, None)
comp = pb._build_skills_system_prompt_inner(Path('~/.hermes/skills'), [], None, None, frozenset(CATS))
print(len(full) - len(comp), "chars saved per call")
```

## 6. Check whether "always on" is real

```bash
hermes config get skills.auto_load
```

A skill absent from that list is loaded on demand only, regardless of what its
description promises. Read the config; do not infer from prose.

## 7. Count calls per turn

Latency is dominated by how many round-trips the prefix gets billed for. From
`state.db`:

```sql
select id, api_call_count, cache_read_tokens,
       cache_read_tokens/api_call_count ctx_per_call
from sessions order by cache_read_tokens desc limit 12;
```

And in-message: turns whose `tool_calls` array has exactly one entry are
serialized turns. A high single-call share means the agent is not batching
parallel tool calls — a free latency win, no config change.

## Pitfalls

- `request_dump` files accumulate; several may exist per session. Pick the one
  matching the session you care about, and check its timestamp — an old dump
  reflects an old config (before a compression or plugin change).
- `chars // 4` is an approximation. Good enough for ranking levers; use the
  provider's own `usage` numbers when you need an absolute figure.
- A dump taken while a plugin was inactive will show the wrong request shape
  (e.g. legacy `thinking` instead of adaptive). Confirm the plugin was live
  before concluding anything from the dump.
- The toolset split depends on `model_tools.get_toolset_for_tool`; tools with no
  registered toolset land in the "core" bucket and can dominate it. Read the
  core bucket per-tool before concluding a toolset is the culprit.
