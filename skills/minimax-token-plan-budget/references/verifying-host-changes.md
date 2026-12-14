# Verifying changes to this host's Hermes setup

How to prove a config/plugin/source change actually took effect — and how not to
chase a false negative. Applies to compression settings, `skills.auto_load`,
plugins, cron jobs, and source patches to the Hermes checkout.

## 1. Confirm the setting landed where you think

```bash
hermes config get compression.threshold_tokens
hermes config get skills.auto_load
python3 -c "import json;print([ (j['id'],j.get('reasoning_effort')) for j in json.load(open('$HERMES_HOME/cron/jobs.json'))['jobs'] if 'trad' in j.get('name','')])"
```

Reading the file back is necessary but NOT sufficient — the value can be
correct on disk and ignored at runtime.

## 2. Prove the RUNTIME honors it

A real `AIAgent` built against the live config is the highest-fidelity check
that does not spend a provider call:

```python
import os, sys
os.environ["HERMES_HOME"] = "~/.hermes"   # assignment, not setdefault
sys.path.insert(0, "~/.hermes/hermes-agent")
from run_agent import AIAgent
from agent.system_prompt import build_system_prompt

agent = AIAgent(model="MiniMax-M3.1-Flash", provider="minimax",
  base_url="https://api.minimax.io/anthropic", api_key="probe",
  api_mode="anthropic", enabled_toolsets=["skills","terminal"],
  platform="desktop", session_id="probe", load_soul_identity=True,
  skip_context_files=False)
prompt = build_system_prompt(agent)
print("auto-load:", "auto-loaded via config" in prompt)
print("threshold:", agent.context_compressor.threshold_tokens)
```

The agent's own startup line is a free confirmation — it prints
`compress at 46% = 400,000 (capped at 400,000 tokens)`.

## 3. Prove the LIVE process honors it

For the gateway, the config is re-read from disk on every inbound message, so
the next turn picks it up. Confirm from the running log, not from disk:

```bash
grep "reasoning_effort" ~/.hermes/logs/agent.log | tail -5
```

A setting that is baked into the agent at construction is invisible to the
gateway's cached-agent signature unless its key is in
`GatewayRunner._CACHE_BUSTING_CONFIG_KEYS`. If a config edit appears to do
nothing on a live gateway, check that list before assuming the edit failed.

## 4. False negatives you will hit

### Stale HERMES_HOME in a long-lived shell

A shell or `execute_code` kernel that exported `HERMES_HOME=/tmp/test_home`
for isolation keeps that value forever. Every later probe then reads a
different home, finds no config.yaml, and falls back to DEFAULT_CONFIG — the
change looks like it never applied.

- Print `get_default_hermes_root()` FIRST in every probe.
- Assign `os.environ["HERMES_HOME"]` — `setdefault` will not override.
- `hermes_constants` memoizes the resolved root, so a wrong value sticks.
- Sanity check: `tr '\0' '\n' < /proc/<pid>/environ | grep HERMES_HOME`.

### A probe reading the wrong file

`build_auto_load_prompt()` returns a **tuple** `(text, names, missing)`, not a
string. Index it before checking for content, or you will assert against the
skill name list.

### The wrong surface

A change proven in a fresh `AIAgent` proves the constructor path. The gateway
has its own agent cache and its own config loader. Verify on the surface the
complaint came from.

## 5. Proving no regression

Diff the failing-test SET between baseline and patched, not the count.

- The canonical `scripts/run_tests.sh` runner cannot run some files from this
  checkout location (it re-execs under `run-in-hermes-env`, which reads a path
  inside the real hermes home that the test guard refuses). On PRISTINE code
  that runner can fail every test in a file. Establish the baseline before
  attributing any failure to your change.
- Use an isolated env when invoking pytest directly. A partially-set
  `HERMES_HOME` still resolves to the real home.
- `/tmp` is a 3.8G tmpfs here. When full, pytest dies with `Errno 28` and
  writes an EMPTY log, which reads as a hang. Point `--basetemp` and `TMPDIR`
  at real disk and check `df -h /tmp` before long runs.

**The strongest proof: a test that FAILS on pristine code and PASSES with the
patch.** Check out the pre-patch file, watch it fail, restore, watch it pass.

## 6. Verify the commit landed correctly

Subagent and hook shells drift to a default committer identity. Set it
explicitly before committing and read it back:

```bash
git config user.name "the user the user" && git config user.email "you@example.com"
git log --pretty=format:'%h %an <%ae> %s' -1
```

The pre-commit hook runs `ruff`, which is not in the venv by default:
`venv/bin/python -m pip install ruff ruff-lint`.

## 7. Stop when the claim is proven

Once the change is applied and verified on the surface that matters, the task
is done. Running a broader suite, re-baselining, or relaunching a superseded
background job is a DIFFERENT task from the one requested. Do it only if asked.
Clean up every background process, temp dir, and probe script you spawned
before reporting — otherwise the user gets notified about finished work and the
loop restarts.
