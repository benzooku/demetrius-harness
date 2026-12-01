---
name: honcho-self-host-install
description: "Install Plastic Labs Honcho memory layer self-hosted."
version: 1.0.0
author: Hermes Agent
license: MIT
metadata:
  hermes:
    tags: [honcho, self-host, docker, postgres, pgvector, redis, embeddings, ollama, minimax]
---

# Honcho Self-Host Install (Docker Compose)

Honcho is a memory layer for agents. Self-hosted install runs Postgres+pgvector, Redis, the API, and the deriver worker as Docker services. Repo: `plastic-labs/honcho`.

## When to use

User asks to install / configure / wire up Honcho self-hosted. Common on this host when combined with Hermes Agent and an Ollama embedding endpoint.

## Hard preconditions (check before starting)

1. **Port 8000 free** — honcho api binds 127.0.0.1:8000. `ss -tln | grep :8000` should be empty.
2. **Embeddings endpoint reachable from inside Docker.** Host Ollama must bind `0.0.0.0:11434` (systemd: `Environment="OLLAMA_HOST=0.0.0.0:11434"`). If only on `127.0.0.1`, the container's `host.docker.internal` resolves to the bridge gateway IP but the host port is unreachable — embeddings silently retry and time out forever.
3. **LLM endpoint reachable.** Honcho's `*_MODEL_CONFIG__TRANSPORT` only supports `openai`/`anthropic`/`gemini` — for Anthropic-compatible APIs you must use the OpenAI-compatible sibling endpoint. Verify the model name exists on the OpenAI-compatible endpoint before wiring it (e.g. `curl -s https://<base>/v1/models -H "Authorization: Bearer $KEY"`).
4. **API key with text-generation + tool calling** — deriver/dialectic/summary/dream all use tool-calling models. Cheaper/smaller models may break tool call schema.
5. **Docker has buildkit enabled** for the recommended compose build (the example compose builds from source, no prebuilt image).

## Bootstrap sequence (do NOT skip the embedding-dim step)

Honcho's migrations create `vector(1536)` columns by default. If your embedding model is a different dim (e.g. Ollama `nomic-embed-text` = 768), the api's startup validator refuses to start with `StartupValidationError: public.documents.embedding dim (1536) does not match EMBEDDING_VECTOR_DIMENSIONS (768)`. The official fix is documented at the top of the upstream honcho repo's
`scripts/configure_embeddings.py` (in the clone you make below):

```
1. alembic upgrade head                              # creates default vector(1536) schema
2. uv run python scripts/configure_embeddings.py     # ALTER columns to target dim
3. start the API and deriver                         # validators refuse to start on mismatch
```

The api container's entrypoint runs alembic for you, but it does NOT run configure_embeddings. So you must trigger it manually after first start. Two clean ways:

- **Blow away pgdata, run `docker compose up -d database` alone, then run alembic + configure_embeddings via `docker compose run --rm --entrypoint '/app/.venv/bin/python' api ...`, then `docker compose up -d` for the rest.** This is the working procedure below.
- Or: start everything, observe the validator failure, then drop the volume and re-do with the alembic-then-configure split.

## Recommended procedure (works end-to-end)

```bash
# 0. Clone
cd ~
git clone --depth 1 https://github.com/plastic-labs/honcho.git
cd honcho

# 1. Write docker-compose.yml — drop host port binds for postgres/redis
#    (host usually has its own 5432/6379). Add:
#      extra_hosts:
#        - "host.docker.internal:host-gateway"
#    to api + deriver so they can reach host-side Ollama.
cp docker-compose.yml.example docker-compose.yml
# ... edit as above

# 2. Write .env (chmod 600 — contains LLM key)
cp .env.template .env
# ... fill in:
#   LLM_OPENAI_API_KEY ...
#   DERIVER_MODEL_CONFIG__MODEL=<model>
#   DERIVER_MODEL_CONFIG__OVERRIDES__BASE_URL=<openai-compatible base, e.g. https://api.minimax.io/v1>
#   DERIVER_MODEL_CONFIG__OVERRIDES__API_KEY=<same key>
#   (DIALECTIC_LEVELS__{minimal,low,medium,high,max}__MODEL_CONFIG__*)
#   (SUMMARY_MODEL_CONFIG__*, DREAM_DEDUCTION_MODEL_CONFIG__*, DREAM_INDUCTION_MODEL_CONFIG__*)
#   EMBEDDING_MODEL_CONFIG__TRANSPORT=openai
#   EMBEDDING_MODEL_CONFIG__MODEL=nomic-embed-text
#   EMBEDDING_MODEL_CONFIG__OVERRIDES__BASE_URL=http://host.docker.internal:11434/v1
#   EMBEDDING_MODEL_CONFIG__OVERRIDES__API_KEY=ollama
#   EMBEDDING_VECTOR_DIMENSIONS=768
#   CACHE_URL=redis://redis:6379/0?suppress=true
#   CACHE_ENABLED=true
chmod 600 .env

# 3. Start just the database first so we can run alembic + configure_embeddings
docker compose up -d database
# wait for healthy (docker compose ps)

# 4. Run alembic + configure_embeddings via one-shot api container
docker compose run --rm \
  -e DB_CONNECTION_URI=postgresql+psycopg://postgres:postgres@database:5432/postgres \
  --entrypoint '/app/.venv/bin/python' api \
  -c "from alembic.config import Config; from alembic import command; cfg=Config('alembic.ini'); command.upgrade(cfg, 'head')"

docker compose run --rm \
  -e DB_CONNECTION_URI=postgresql+psycopg://postgres:postgres@database:5432/postgres \
  --entrypoint '/app/.venv/bin/python' api \
  scripts/configure_embeddings.py --yes

# 5. Start everything
docker compose up -d
sleep 5
docker compose ps          # all healthy

# 6. Verify
curl -sS http://127.0.0.1:8000/health   # {"status":"ok"}
docker logs honcho-deriver-1 --tail 20  # should show "Running main loop" + ReconcilerScheduler started
```

## Systemd edit for Ollama (host-side)

Container → host Ollama requires Ollama to bind to `0.0.0.0`. Edit `/etc/systemd/system/ollama.service`, add `Environment="OLLAMA_HOST=0.0.0.0:11434"` line, then `systemctl daemon-reload && systemctl restart ollama`. Verify with `ss -tln | grep 11434` — should show `0.0.0.0:11434` not `127.0.0.1:11434`.

`sudo` is interactive and runtime-blocks password piping. Either run the sudo commands manually in your own terminal, or set `SUDO_PASSWORD` in `~/.hermes/.env` (the runtime's documented channel for passwordless elevation).

## Smoke test (end-to-end, exercises LLM + embeddings)

```bash
WS=smoke-$(date +%s); SESS="sess-$(date +%s)"
curl -sS -X POST http://127.0.0.1:8000/v3/workspaces -H 'content-type: application/json' \
  -d "{\"id\":\"$WS\",\"name\":\"smoke-test\"}"
curl -sS -X POST "http://127.0.0.1:8000/v3/workspaces/$WS/peers" -H 'content-type: application/json' \
  -d '{"id":"user","name":"user"}'
curl -sS -X POST "http://127.0.0.1:8000/v3/workspaces/$WS/sessions" -H 'content-type: application/json' \
  -d "{\"id\":\"$SESS\"}"
curl -sS -X POST "http://127.0.0.1:8000/v3/workspaces/$WS/sessions/$SESS/messages" \
  -H 'content-type: application/json' \
  -d '{"messages":[{"peer_id":"user","content":"some content","created_at":"2026-07-30T12:00:00Z"}]}'
# wait ~15s, then check deriver logs for polling + conclusion extraction
```

## Common pitfalls

- **`docker compose up -d` is flagged as long-running** by the runtime — use `background=true` and `process(action='wait')` to poll.
- **`POST /v3/workspaces/` returns 307** — FastAPI trimming trailing slash. Use `/v3/workspaces` (no trailing slash).
- **`SessionCreate` body requires `id`** even though it's `get_or_create`.
- **Adding peers requires `{"peer_id": "user"}` per peer**, not `{"peer_ids": ["user"]}` — schema is a dict-keyed object, not a list.
- **The validator complains about embedding dim** → see bootstrap sequence above.
- **Embeddings time out but minimax/OpenAI works** → Ollama is bound to 127.0.0.1 only. Run the systemd fix.
- **The api process restarts on every healthcheck failure** — read fresh logs (the timestamp tells you if it's the old failure).
- **Putting the LLM key in multiple env vars** (LLM_OPENAI_API_KEY + DERIVER_*_API_KEY) is intentional — honor your `.env` for minimax-style shared keys.

## Wiring into Hermes Agent (separate step)

Honcho has an MCP server. After the API is up, add it via `hermes mcp add honcho --transport http --url http://127.0.0.1:8000` (or equivalent). Hermes config gets the workspace + session id patterns from there. This is the next step after the api is healthy.
