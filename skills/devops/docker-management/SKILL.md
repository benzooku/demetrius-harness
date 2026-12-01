---
name: docker-management
description: Manage Docker containers, images, volumes, and Compose.
version: 1.0.0
author: sprmn24
license: MIT
platforms: [linux, macos, windows]
metadata:
  hermes:
    tags: [docker, containers, devops, infrastructure, compose, images, volumes, networks, debugging]
    category: devops
    requires_toolsets: [terminal]
---

# Docker Management

Manage Docker containers, images, volumes, networks, and Compose stacks using standard Docker CLI commands. No additional dependencies beyond Docker itself.

## When to Use

- Run, stop, restart, remove, or inspect containers
- Build, pull, push, tag, or clean up Docker images
- Work with Docker Compose (multi-service stacks)
- Manage volumes or networks
- Debug a crashing container or analyze logs
- Check Docker disk usage or free up space
- Review or optimize a Dockerfile

## Prerequisites

- Docker Engine installed and running
- User added to the `docker` group (or use `sudo`)
- Docker Compose v2 (included with modern Docker installations)

Quick check:

```bash
docker --version && docker compose version
```

## Quick Reference

| Task | Command |
|------|---------|
| Run container (background) | `docker run -d --name NAME IMAGE` |
| Stop + remove | `docker stop NAME && docker rm NAME` |
| View logs (follow) | `docker logs --tail 50 -f NAME` |
| Shell into container | `docker exec -it NAME /bin/sh` |
| List all containers | `docker ps -a` |
| Build image | `docker build -t TAG .` |
| Compose up | `docker compose up -d` |
| Compose down | `docker compose down` |
| Disk usage | `docker system df` |
| Cleanup dangling | `docker image prune && docker container prune` |

## Procedure

### 1. Identify the domain

Figure out which area the request falls into:

- **Container lifecycle** → run, stop, start, restart, rm, pause/unpause
- **Container interaction** → exec, cp, logs, inspect, stats
- **Image management** → build, pull, push, tag, rmi, save/load
- **Docker Compose** → up, down, ps, logs, exec, build, config
- **Volumes & networks** → create, inspect, rm, prune, connect
- **Troubleshooting** → log analysis, exit codes, resource issues

### 2. Container operations

**Run a new container:**

```bash
# Detached service with port mapping
docker run -d --name web -p 8080:80 nginx

# With environment variables
docker run -d -e POSTGRES_PASSWORD=secret -e POSTGRES_DB=mydb --name db postgres:16

# With persistent data (named volume)
docker run -d -v pgdata:/var/lib/postgresql/data --name db postgres:16

# For development (bind mount source code)
docker run -d -v $(pwd)/src:/app/src -p 3000:3000 --name dev my-app

# Interactive debugging (auto-remove on exit)
docker run -it --rm ubuntu:22.04 /bin/bash

# With resource limits and restart policy
docker run -d --memory=512m --cpus=1.5 --restart=unless-stopped --name app my-app
```

Key flags: `-d` detached, `-it` interactive+tty, `--rm` auto-remove, `-p` port (host:container), `-e` env var, `-v` volume, `--name` name, `--restart` restart policy.

**Manage running containers:**

```bash
docker ps                        # running containers
docker ps -a                     # all (including stopped)
docker stop NAME                 # graceful stop
docker start NAME                # start stopped container
docker restart NAME              # stop + start
docker rm NAME                   # remove stopped container
docker rm -f NAME                # force remove running container
docker container prune           # remove ALL stopped containers
```

**Interact with containers:**

```bash
docker exec -it NAME /bin/sh          # shell access (use /bin/bash if available)
docker exec NAME env                   # view environment variables
docker exec -u root NAME apt update    # run as specific user
docker logs --tail 100 -f NAME         # follow last 100 lines
docker logs --since 2h NAME            # logs from last 2 hours
docker cp NAME:/path/file ./local      # copy file from container
docker cp ./file NAME:/path/           # copy file to container
docker inspect NAME                    # full container details (JSON)
docker stats --no-stream               # resource usage snapshot
docker top NAME                        # running processes
```

### 3. Image management

```bash
# Build
docker build -t my-app:latest .
docker build -t my-app:prod -f Dockerfile.prod .
docker build --no-cache -t my-app .              # clean rebuild
DOCKER_BUILDKIT=1 docker build -t my-app .       # faster with BuildKit

# Pull and push
docker pull node:20-alpine
docker login ghcr.io
docker tag my-app:latest registry/my-app:v1.0
docker push registry/my-app:v1.0

# Inspect
docker images                          # list local images
docker history IMAGE                   # see layers
docker inspect IMAGE                   # full details

# Cleanup
docker image prune                     # remove dangling (untagged) images
docker image prune -a                  # remove ALL unused images (careful!)
docker image prune -a --filter "until=168h"   # unused images older than 7 days
```

### 4. Docker Compose

```bash
# Start/stop
docker compose up -d                   # start all services detached
docker compose up -d --build           # rebuild images before starting
docker compose down                    # stop and remove containers
docker compose down -v                 # also remove volumes (DESTROYS DATA)

# Monitoring
docker compose ps                      # list services
docker compose logs -f api             # follow logs for specific service
docker compose logs --tail 50          # last 50 lines all services

# Interaction
docker compose exec api /bin/sh        # shell into running service
docker compose run --rm api npm test   # one-off command (new container)
docker compose restart api             # restart specific service

# Validation
docker compose config                  # validate and view resolved config
```

**Minimal compose.yml example:**

```yaml
services:
  api:
    build: .
    ports:
      - "3000:3000"
    environment:
      - DATABASE_URL=postgres://user:pass@db:5432/mydb
    depends_on:
      db:
        condition: service_healthy

  db:
    image: postgres:16-alpine
    environment:
      POSTGRES_USER: user
      POSTGRES_PASSWORD: pass
      POSTGRES_DB: mydb
    volumes:
      - pgdata:/var/lib/postgresql/data
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U user"]
      interval: 10s
      timeout: 5s
      retries: 5

volumes:
  pgdata:
```

### 5. Volumes and networks

```bash
# Volumes
docker volume ls                       # list volumes
docker volume create mydata            # create named volume
docker volume inspect mydata           # details (mount point, etc.)
docker volume rm mydata                # remove (fails if in use)
docker volume prune                    # remove unused volumes

# Networks
docker network ls                      # list networks
docker network create mynet            # create bridge network
docker network inspect mynet           # details (connected containers)
docker network connect mynet NAME      # attach container to network
docker network disconnect mynet NAME   # detach container
docker network rm mynet                # remove network
docker network prune                   # remove unused networks
```

### 6. Disk usage and cleanup

Always start with a diagnostic before cleaning:

```bash
# Check what's using space
docker system df                       # summary
docker system df -v                    # detailed breakdown

# Targeted cleanup (safe)
docker container prune                 # stopped containers
docker image prune                     # dangling images
docker volume prune                    # unused volumes
docker network prune                   # unused networks

# Aggressive cleanup (confirm with user first!)
docker system prune                    # containers + images + networks
docker system prune -a                 # also unused images
docker system prune -a --volumes       # EVERYTHING — named volumes too
```

**Warning:** Never run `docker system prune -a --volumes` without confirming with the user. This removes named volumes with potentially important data.

## Publishing a signed image to a registry

Cutting a release image — verifying the registry target exists, signing with cosign keyless, and writing release notes that survive being checked — has its own recipe: `references/publishing-signed-images.md`. Load it when the task involves pushing an image to a registry, cutting a release tag, or writing a CHANGELOG.

Three rules from it that belong in every workflow:

- **Verify the registry target exists** (`api.github.com/orgs/<org>` vs `/users/<user>`) before writing a workflow that pushes there. A private-or-missing org returns 404 and the push fails only after the tag is cut.
- **Only pass build-args the Dockerfile declares.** `grep -n '^ARG ' Dockerfile` first — docker silently ignores an undeclared one, so the build goes green and the value never reaches the image.
- **Sign and verify in the same workflow.** The verify step is what makes the release trustworthy; publish the exact verify command in the notes.

## Pitfalls

| Problem | Cause | Fix |
|---------|-------|-----|
| Container exits immediately | Main process finished or crashed | Check `docker logs NAME`, try `docker run -it --entrypoint /bin/sh IMAGE` |
| "port is already allocated" | Another process using that port | `docker ps` or `lsof -i :PORT` to find it |
| "no space left on device" | Docker disk full | `docker system df` then targeted prune |
| Can't connect to container | App binds to 127.0.0.1 inside container | App must bind to `0.0.0.0`, check `-p` mapping |
| Permission denied on volume | UID/GID mismatch host vs container | Use `--user $(id -u):$(id -g)` or fix permissions |
| Compose services can't reach each other | Wrong network or service name | Services use service name as hostname, check `docker compose config` |
| Build cache not working | Layer order wrong in Dockerfile | Put rarely-changing layers first (deps before source code) |
| Image too large | No multi-stage build, no .dockerignore | Use multi-stage builds, add `.dockerignore` |
| Variable in `command:` ends up literal `${VAR}` | Compose ran the substitution but the shell didn't, OR you wrote `$$` (escape) when you meant plain `${VAR}` | Drop the `$$` escape; `command:` is argv-form, not shell. Compose DOES substitute `${VAR}` for you from `environment:` / `env_file:`. See "Compose `${VAR}` substitution" below. |
| Child shell can't find host binaries (e.g. linuxbrew) | `command:` starts with a non-login shell that doesn't source `/etc/profile.d/*.sh`, and the container's PATH doesn't include host bind-mount paths | Set `PATH` explicitly in `environment:` to include the bind-mounted paths, OR launch with `bash --login` to source profile.d |
| `set -u` scripts crash with `VAR: unbound variable` from inside container | ttyd / entrypoints don't export USER/SHELL/PATH by default; bash only sets HOME/PWD itself | Add explicit `USER`, `HOME`, `TERM`, `PATH` to compose `environment:` block |
| Container shows `unhealthy` but the service works fine | The healthcheck command itself is broken: tool missing from the image (e.g. `ping: not found` in a slim/flaresolverr image), or it probes `127.0.0.1` while the app binds only the container IP | Read `docker inspect NAME --format '{{json .State.Health}}'` — the `Output` field names the broken command. Replace with an in-image tool probing the real bind address (see "Phantom unhealthy healthchecks" below) |

## Verification

After any Docker operation, verify the result:

- **Container started?** → `docker ps` (check status is "Up")
- **Logs clean?** → `docker logs --tail 20 NAME` (no errors)
- **Port accessible?** → `curl -s http://localhost:PORT` or `docker port NAME`
- **Image built?** → `docker images | grep TAG`
- **Compose stack healthy?** → `docker compose ps` (all services "running" or "healthy")
- **Disk freed?** → `docker system df` (compare before/after)

## Dockerfile Optimization Tips

When reviewing or creating a Dockerfile, suggest these improvements:

1. **Multi-stage builds** — separate build environment from runtime to reduce final image size
2. **Layer ordering** — put dependencies before source code so changes don't invalidate cached layers
3. **Combine RUN commands** — fewer layers, smaller image
4. **Use .dockerignore** — exclude `node_modules`, `.git`, `__pycache__`, etc.
5. **Pin base image versions** — `node:20-alpine` not `node:latest`
6. **Run as non-root** — add `USER` instruction for security
7. **Use slim/alpine bases** — `python:3.12-slim` not `python:3.10`

## Compose `${VAR}` substitution in `command:` — the `$$` footgun

**Symptom:** A `command:` line uses `${SOME_VAR}` and you see `${SOME_VAR}` as a literal string in `docker exec NAME cat /proc/1/cmdline`. Auth fails, paths are wrong, the program refuses to start.

**Mental model (this is the part most docs get wrong):**

- `command:` in docker-compose is passed as **argv to the container's entrypoint**, NOT executed via a shell.
- Compose itself does ONE pass of `${VAR}` substitution using values from `environment:` and `env_file:` BEFORE handing the string to docker.
- If you run a shell from `command:`, that shell then does its OWN variable expansion on the already-substituted string.
- `$$` in a Compose file means "literal `$`" — i.e. it disables Compose's substitution and leaves `${VAR}` for the shell to expand. Useful when you WANT the shell to expand. NOT what you want when you want Compose to substitute a value from your env file.

**Decision tree:**

| What you wrote | What you probably meant | Fix |
|---|---|---|
| `--credential ${TTYD_PASSWORD}` (no `$$`) | Use Compose-substituted value from `env_file:` | ✅ This is correct. Compose will substitute from `.env`. |
| `--credential $${TTYD_PASSWORD}` | Same as above, "escaping for safety" | ❌ Compose sees `$$`, leaves it as literal `${TTYD_PASSWORD}`, shell tries to expand an undefined var (or `${VAR}` literal is passed if no shell involved). Symptom: auth always 401, or the literal string in `/proc/1/cmdline`. **Drop the `$$`.** |
| `--sh-cmd 'echo $HOME'` | Have the shell expand `$HOME` at runtime | ✅ Use `$$HOME` so Compose leaves it as `$HOME` for the shell to expand. |
| `--arg ${HOSTNAME}` where HOSTNAME comes from compose env | Use Compose-substituted value | ✅ Plain `${HOSTNAME}`. |

**Verification when something's wrong:**

```bash
# Inside the running container, see the literal argv:
docker exec NAME cat /proc/1/cmdline | tr '\0' ' '; echo

# What you should see for `--credential user:${PASSWORD}` after correct substitution:
# ... --credential user:abc123 ...
# What you'll see if you accidentally wrote `$${PASSWORD}`:
# ... --credential user:${PASSWORD} ...
```

**Bonus:** Always test the auth path end-to-end after a credential change. `curl -s -o /dev/null -w "%{http_code}\n" -u "user:pass" http://localhost:PORT/` should return 200, not 401.

## ttyd (web terminal) in compose — full hardening recipe

Web-terminal containers like `tsl0922/ttyd` are a common self-host pattern but the default `image: tsl0922/ttyd` runs **as root, with no auth, on 0.0.0.0** — three independent "please pwn me" signals. Here's the minimum acceptable hardening, all in one compose snippet:

```yaml
services:
  ttyd:
    image: tsl0922/ttyd:latest
    container_name: ttyd
    init: true
    user: "1000:1000"                            # don't run as root
    working_dir: /home/youruser                  # ttyd's default CWD is /root; use the unprivileged home
    env_file:
      - .env                                     # holds TTYD_PASSWORD=<random-32-char>
    environment:
      - USER=youruser                            # ttyd child shells don't export USER by default;
      - HOME=/home/youruser                      # any `set -u` script that reads $USER will crash
      - TERM=xterm-256color                      # without it, backspace / colors break in the web UI
      - PATH=/home/linuxbrew/.linuxbrew/bin:/home/linuxbrew/.linuxbrew/sbin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
    command: >
      ttyd
        --port 7681
        --interface 0.0.0.0
        --credential youruser:${TTYD_PASSWORD}
        --uid 1000 --gid 1000
        bash --login
    volumes:
      - /etc/passwd:/etc/passwd:ro               # so UID 1000 resolves to "youruser" inside container
      - /etc/group:/etc/group:ro
      - /home:/home                              # gives the shell access to your dotfiles / linuxbrew
      - /tmp:/tmp
    ports:
      - "7681:7681"
    restart: unless-stopped
    security_opt:
      - no-new-privileges:true
    cap_drop:
      - ALL
    cap_add:
      - CHOWN
      - DAC_OVERRIDE
      - SETUID
      - SETGID
```

**`.env` (chmod 600, gitignored):**

```bash
TTYD_PASSWORD=$(openssl rand -base64 24 | tr -d '/+=' | head -c 32)
```

**Three layers of "don't be root":**
1. `user: "1000:1000"` — the ttyd *parent* process runs unprivileged.
2. `--uid 1000 --gid 1000` — the *spawned bash* runs unprivileged (defense in depth in case ttyd itself has a privilege-escape bug).
3. `cap_drop: ALL` + `cap_add: CHOWN,DAC_OVERRIDE,SETUID,SETGID` — only the Linux capabilities ttyd actually needs, nothing else.

**Verification after `docker compose up -d`:**

```bash
# 1. Not root
docker exec ttyd whoami           # → youruser (not root)
docker exec ttyd id               # → uid=1000(youruser) gid=1000(youruser)

# 2. Port binding (intentional: 0.0.0.0 only because Basic Auth is enforced)
ss -tlnp | grep 7681              # → LISTEN 0.0.0.0:7681 (or 127.0.0.1 if you tightened it)

# 3. Auth enforced
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:7681/        # → 401
curl -s -o /dev/null -w "%{http_code}\n" -u "user:pass" http://localhost:7681/  # → 200

# 4. Child shell has env vars set (otherwise `set -u` scripts in your .bashrc crash)
docker exec ttyd bash --login -c 'echo "USER=$USER HOME=$HOME PWD=$PWD"'
```

**Common follow-up bugs (all from real runs):**
- `$${PASSWORD}` literal in argv — see the section above.
- `bash` instead of `bash --login` — `~/.bash_profile` / `/etc/profile.d/*.sh` don't get sourced, so PATH additions from linuxbrew / asdf / volta never apply. Symptom: every interactive command can't find tools.
- Missing `USER` env — linuxbrew's `brew shellenv` eval calls `${USER}` inside a `set -u` script and crashes the prompt init.
- `working_dir` left at default — ttyd starts in `/root` (mode 755, owned by root), so any tool that checks "can the current user read PWD?" (like `brew`, `git`, etc.) fails with "current working directory must be readable to $USER".
- Port binding 0.0.0.0 with no auth — see the security note above. Always pair these.

## Protecting a container that ships no login

Some apps have no authentication at all - no login page, no API-key check,
no setting to enable one. When the user asks to "enable the login" for
such a service, the fix is not inside the app. Put a reverse proxy with
HTTP Basic Auth in front of it and publish the proxy's port instead.

```yaml
services:
  app:
    image: vendor/app:latest
    # NOTE: no `ports:` here anymore - the app must not be reachable directly

  proxy:
    image: caddy:2-alpine
    container_name: proxy
    restart: unless-stopped
    volumes:
      - ./caddy/Caddyfile:/etc/caddy/Caddyfile:ro
    ports:
      - "5005:80"          # host port -> proxy container port
    depends_on:
      - app
```

```
{
    admin off
    auto_https off
}

:80 {
    basic_auth {
        <user> <bcrypt-hash>
    }
    reverse_proxy app:5000
}
```

- **The site address is the container's port, not the host's.** With
  `5005:80` the site block is `:80`; the host-to-container mapping does
  the translation. Writing the host port makes Caddy listen on a port
  nothing is mapped to.
- **Generate the hash with `caddy hash-password --plaintext <pw>`** and
  keep only the hash in the config file. `admin off` matters - the admin
  API is a second unauthenticated control surface.
- **Validate before starting:** `caddy validate --config /etc/caddy/Caddyfile
  --adapter caddyfile`. A running-but-broken proxy answers 502 and looks
  like the app broke.
- **Removing the app's own `ports:` entry is part of the job.** Leaving it
  publishes the unauthenticated app directly and the proxy protects
  nothing.
- **Keep service-to-service traffic off the proxy.** Other containers
  should call the app by its service name on the docker network, so the
  app's own API-key check stays the application-layer auth and internal
  callers need no proxy credentials.
- **Verify all three auth states**, plus the app's own CSRF behaviour if
  it checks `Origin`/`Referer` - a proxy that rewrites those headers
  breaks the check silently:

```bash
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:5005/                 # 401
curl -s -o /dev/null -w "%{http_code}\n" -u "user:pass" http://localhost:5005/ # 200
curl -s -o /dev/null -w "%{http_code}\n" -u "user:wrong" http://localhost:5005/ # 401
```

The `self-hosted-media-stack` skill has the worked example of this pattern
plus the per-service credential-reset recipes for a music stack.

## When to escalate beyond this skill

- **Hardening beyond what compose offers** (network policies, AppArmor/SELinux profiles, custom seccomp) → `host-security-audit` skill.
- **Reverse proxy with TLS + nicer auth** (Caddy, oauth2-proxy, Authelia) → use `host-security-audit` plus the relevant reverse-proxy skill if one is loaded.
- **Multi-container ttyd fleet** (per-user, per-project) → consider a different tool (ttyd isn't designed for this; `wetty`, `gotty`, or `WebSSH2` may fit better, but each has its own auth story).

