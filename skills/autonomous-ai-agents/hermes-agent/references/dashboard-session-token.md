# Dashboard session token (for authenticated dashboard API calls)

The dashboard gates its `/api/*` routes behind a session cookie. Some
endpoints — notably the plugin-activation route used to force a plugin
rescan in the dashboard process — need a valid session even when called
from localhost.

The `basic` auth provider issues **stateless HMAC-signed tokens**, so a
session can be minted locally from the configured signing secret. No
password is involved and nothing is written to disk.

## Mint a cookie and call the endpoint

```python
import json, time, urllib.request, yaml, importlib.util, sys

HERMES = "~/.hermes"
sys.path.insert(0, f"{HERMES}/hermes-agent")

cfg = yaml.safe_load(open(f"{HERMES}/config.yaml"))
sect = cfg["dashboard"]["basic_auth"]

# The provider module owns _resolve_secret + _sign — reuse them rather than
# reimplementing the encoding (base64/hex vs raw secret, payload shape).
spec = importlib.util.spec_from_file_location(
    "basic_auth", f"{HERMES}/hermes-agent/plugins/dashboard_auth/basic/__init__.py")
m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)

secret = m._resolve_secret(sect)
at = m._sign({"sub": sect["username"], "kind": "access",
              "exp": int(time.time()) + 3600}, secret)

req = urllib.request.Request(
    f"http://127.0.0.1:{port}/api/dashboard/agent-plugins/activate",
    data=json.dumps({"name": "<plugin-name>",
                      "home": f"{HERMES}"}).encode(),
    method="POST",
    headers={"Content-Type": "application/json",
             "Cookie": f"hermes_session_at={at}; hermes_session_provider=basic"})
print(urllib.request.urlopen(req, timeout=120).read().decode())
```

Find the dashboard port from the serve record rather than guessing:

```bash
cat ~/.local/state/hermes/gateway-locks/host-serve.json   # -> {"port": ..., "pid": ...}
```

## Why the cookie and not the host token

`~/.local/state/hermes/gateway-locks/host-serve.token` authenticates
**gateway** control-socket verbs (`reload-plugins`). The dashboard's HTTP
routes want a **session cookie** instead. Sending the host token as
`X-Hermes-Session-Token` to a cookie-gated dashboard returns
`401 {"reason": "no_cookie"}` — the two auth schemes are not
interchangeable.

## Notes

- The secret in `dashboard.basic_auth.secret` is used raw if it is not valid
  base64/hex; `_resolve_secret` handles that, so always call it.
- If `basic_auth.secret` is unset, the provider generates a **random
  per-process** key — sessions then do not survive a restart and cannot be
  minted externally. Set `dashboard.basic_auth.secret` for stable sessions.
- This mints a real session for the dashboard as the local user. It is not a
  bypass: it authenticates as the account the config already defines.
