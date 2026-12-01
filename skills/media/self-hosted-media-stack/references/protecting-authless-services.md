# Protecting a helper service that ships no login

Some helper apps in this stack have no authentication at all - not a weak
one, none. The upstream has no login page, no API-key check on the web
routes, and no setting to turn one on. When the user asks to "enable the
login" for such a service, the fix is not inside the app.

## The pattern: reverse proxy with HTTP Basic Auth

Put a proxy in front of it, publish the proxy's port instead of the app's,
and let the app stay unexposed on the docker network.

```yaml
  caddy:
    container_name: caddy
    image: caddy:2-alpine
    restart: unless-stopped
    volumes:
      - ./caddy/Caddyfile:/etc/caddy/Caddyfile:ro
    ports:
      - 5005:80
    depends_on:
      - <helper-service>
```

`Caddyfile`:

```
{
    admin off
    auto_https off
}

:80 {
    basic_auth {
        <user> <bcrypt-hash>
    }
    reverse_proxy <helper-service>:5000
}
```

The site address is the **container's** port, not the host's. `5005:80`
publishes host 5005 to container 80, so the site block is `:80`. Writing
`:5005` makes Caddy listen on a port nothing is mapped to.

Generate the hash with `caddy hash-password --plaintext <password>`, never
store the plaintext in the config file. `admin off` is not optional - the
admin API is a second, unauthenticated control surface on the container.

## Keep the two traffic paths separate

The proxy exists for **browsers**. Service-to-service calls should keep
going straight to the app on the docker network:

- The app's own API-key check (if it has one) stays the application-layer
  auth for internal callers, and the proxy's Basic Auth does not have to be
  taught to them.
- The proxy does not need to forward credentials, and the app does not need
  to know a proxy exists.
- If the app enforces an Origin/Referer CSRF check, browser traffic through
  the proxy must still satisfy it. Verify that a same-origin POST still
  succeeds and a cross-site POST is still refused after the proxy is in
  place - a proxy that strips or rewrites `Origin` breaks it silently.

## Verification

```bash
# no credentials -> 401
curl -s -o /dev/null -w "%{http_code}\n" http://localhost:5005/
# right credentials -> 200
curl -s -o /dev/null -w "%{http_code}\n" -u "<user>:<password>" http://localhost:5005/
# wrong password -> 401
curl -s -o /dev/null -w "%{http_code}\n" -u "<user>:wrong" http://localhost:5005/
```

Then check the app's own CSRF behaviour through the proxy:

```bash
# cross-site POST must still be refused
curl -s -X POST -H "Origin: https://evil.example.com" -u "<user>:<password>" \
  http://localhost:5005/<some-post-route> -w "\n%{http_code}\n"
# same-origin POST must still pass
curl -s -X POST -H "Origin: http://localhost:5005" -u "<user>:<password>" \
  http://localhost:5005/<some-post-route> -w "\n%{http_code}\n"
```

## Pitfalls

- **The site address port is the container port.** The host-to-container
  mapping is what translates it. Check `docker ps` for the published port
  and write the container side in the site block.
- **Validate the config before starting the container.** `caddy validate
  --config /etc/caddy/Caddyfile --adapter caddyfile` catches a malformed
  block; a running-but-broken proxy answers 502 and looks like the app
  broke.
- **Removing the app's published port is part of the job.** Leaving the old
  `ports:` entry alongside the proxy publishes the unauthenticated app
  directly and the proxy protects nothing.
- **Do not put Basic Auth in front of an app that already has its own
  login** unless the user asked for it - you end up with two login
  prompts and two places to rotate a credential.
- **Check whether other tooling points at the old host port.** A homepage
  dashboard tile, a bookmark, or another container's config will keep using
  it and will start hitting a 401.
