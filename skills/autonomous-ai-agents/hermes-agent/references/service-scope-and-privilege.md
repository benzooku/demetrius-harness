# Gateway and dashboard service scope, and what `hermes update` can restart

## The two scopes

`hermes gateway install` writes a **user** unit by default. `--system` is the
opt-in that writes the unit under `/etc/systemd/system/`. The dashboard has no
installer, so a dashboard unit is hand-written in whichever scope you pick.

A user unit survives logout only when `loginctl show-user <user>
--property=Linger` reports `yes`. Without linger the service dies with the
session, which reads as "the gateway stopped for no reason".

## Why an update complains about a system unit

The update drains and restarts every runtime it finds. Restarting a **system**
unit requires elevation that an ordinary session does not have, so the update
refuses with `no privilege to start system unit <name>` and leaves the service
on pre-update code. The same warning then repeats on every later CLI call,
because each invocation retries the restart of a gateway an interrupted update
left paused. A **user**-scope unit needs no elevation, so the update restarts
it itself.

Check which scope a service actually lives in before theorising about the
failure:

```bash
systemctl list-unit-files | grep -i hermes           # system scope
systemctl --user list-unit-files | grep -i hermes    # user scope
```

## Choosing

User scope is the durable fix: it removes the elevation question entirely, so
an update can drain and restart both services on its own. It needs linger, and
a hand-written dashboard unit. Keeping the system units means the update will
keep asking for elevation it cannot get; the fix belongs to whoever owns the
host, not to the update.

Either route needs root once, to install.

## The trap: you cannot cut over from inside the gateway

A session that is itself running under the gateway cannot stop, restart or
uninstall it: the terminal tool refuses, because a signal to the unit
propagates to the session's own children. Confirm where you are before
planning a cutover, by comparing the gateway unit's `MainPID` against your own
process ancestry.

Write the unit files from inside, then run the stop / disable / start from a
shell outside the gateway. Hand the user the exact commands rather than
reporting the cutover as blocked.
