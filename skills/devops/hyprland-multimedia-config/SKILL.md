---
name: hyprland-multimedia-config
description: Wire Hyprland multimedia keys, window rules, and deprecation fixes on NixOS.
version: 0.1.0
author: the user (your-handle), Hermes Agent
license: MIT
platforms: [linux]
metadata:
  hermes:
    tags: [nixos, hyprland, audio, brightness, multimedia]
    related_skills: []
---

# Hyprland Multimedia Config (NixOS)

## Overview

Add multimedia key bindings (brightness, volume, play/pause, next/prev) and
"above-9" workspace assignments (e.g. Zen → 10, Vesktop → 11) to a Hyprland
config on a NixOS box using Home Manager. Also covers auditing a live
Hyprland config for deprecated options, deploying it, and reversing a change
without leaving the user's desktop in a different state than they asked for.
Covers the potholes that bite specifically on Hyprland 0.55+ with the
home-manager `programs.hyprland` module.

## When to Use

- User asks to make laptop media keys work (brightness, volume, play, skip).
- User wants apps to open on a specific workspace (Zen on 10, Discord on 11, etc.).
- User adds a new window rule / key bind / autostart to `~/nixos/home/hypr/`.
- A media key press silently does nothing and you suspect permission or class mismatch.

Don't use for: sway/waybar/i3-only setups, or non-NixOS distros (paths and
module names differ). Don't use for AGS widget code — that's a separate skill.

## Prerequisites

- `brightnessctl`, `playerctl`, `wpctl` are present in `environment.systemPackages`
  (or `home.packages`) on the laptop.
- Pipewire + WirePlumber running for `wpctl` (`services.pipewire`).
- `users.users.<name>.extraGroups` includes `"video"` for brightnessctl writes.
- User SSH access to the laptop with sudo via `echo <pw> | sudo -S` (no NOPASSWD).

## Procedure

1. **Find which config is actually live.** On Hyprland 0.55+, `hyprland.lua` is
   loaded in preference to `hyprland.conf`. Check `~/.config/hypr/` for symlinks
   from `/nix/store/...home-manager-files/.config/hypr/`; if only `.lua` is
   symlinked (`.conf` missing on disk), `.lua` is the live config even though
   the user's `.conf` source file looks untouched.
   **Do not mirror changes to both.** The `.conf` is an orphaned pre-0.55
   leftover (see Pitfalls). Edit only the `.lua`. Leave the `.conf` on disk
   even after confirming nothing symlinks or references it — deleting a file
   the user never asked you to touch is an unrequested change to their tree.
   Report it as removable and let them decide.
2. **Add the brightnessctl udev rule.** Without it, `brightnessctl set`
   fails with "Operation not permitted" even when the user is in `video`. Add
   `services.udev.packages = [ pkgs.brightnessctl ];` to `configuration.nix`.
   Rebuild, then on the live system run once:
   `sudo chgrp video /sys/class/backlight/<dev>/brightness && sudo chmod g+w /sys/class/backlight/<dev>/brightness` —
   the rule only fires on `add`, so re-triggering it on existing devices needs
   the manual `chgrp`/`chmod` until next boot.
3. **Add media keybinds.** Use `binde` (fires on press) for one-shot XF86 keys
   under `~/.config/hypr/hyprland.lua`. Bind to `wpctl` for audio,
   `brightnessctl` for brightness, `playerctl` for media. Only the `.lua` is
   symlinked into `~/.config/hypr/`.
4. **Bind above-9 workspaces.** Reserved keys: `SUPER+0` → ws 10 (default
   convention), and pick a free key for ws 11+ (F11 is usually unbound).
   Add explicit binds for both `workspace` (focus) and `movetoworkspace` (move).
5. **Set window rules.** Use `windowrulev2` (or `hl.window_rule` in Lua) with
   `class:^(<name>)$`. **Check the actual class — not the binary name and
   not the `Exec` field in the `.desktop` file.** Run `hyprctl clients -j` on
   a live window of the app to see the real `class` string.
6. **Deploy.** `echo <pw> | sudo -S nixos-rebuild switch --flake ~/nixos#main`
   from SSH. Then in the user's tty1 session (or with the right env vars in
   SSH — see Pitfalls): `hyprctl reload`.
7. **Verify.** Test by *launching* the app from a shell, not by inspecting
   binds — bind structure shows `dispatcher: __lua, arg: N` for Lua-managed
   binds and tells you nothing about whether the args are right. Probe:
   ```
   hyprctl clients -j | jq '.[].class'
   ```
   Confirm a freshly-launched instance lands on the expected workspace.

## Reversing a config change

Rules and window state derived from a config outlive the file edit. A revert
needs three things in order: restore the files, redeploy
(`nixos-rebuild switch` + `hyprctl reload`), then reset live state the
restored config does not produce — a window rule applies at window creation,
so a window opened while it was live keeps its effects (e.g. a pseudo-tiled
window stays content-sized and centred in its tile) until you toggle it off.

Give the user the undo rather than waiting to be asked: a tree with no
version control gets a baseline commit and a tag first, so reverting is
`git revert HEAD` or `git reset --hard original`.

Full recipe: `references/reverting-remote-config-changes.md`.

## Quick Reference

```nix
# ~/.nixos/nix/configuration.nix
services.udev.packages = [ pkgs.brightnessctl ];
```

```ini
# ~/nixos/home/hypr/hyprland.conf
binde = , XF86MonBrightnessUp,   exec, brightnessctl set +10%
binde = , XF86MonBrightnessDown, exec, brightnessctl set 10%-
binde = , XF86AudioRaiseVolume, exec, wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%+
binde = , XF86AudioLowerVolume, exec, wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%-
binde = , XF86AudioMute,        exec, wpctl set-mute @DEFAULT_AUDIO_SINK@ toggle
binde = , XF86AudioMicMute,     exec, wpctl set-mute @DEFAULT_AUDIO_SOURCE@ toggle
binde = , XF86AudioPlay, exec, playerctl play-pause
binde = , XF86AudioPause, exec, playerctl play-pause
binde = , XF86AudioNext, exec, playerctl next
binde = , XF86AudioPrev, exec, playerctl previous

binde = $mainMod, 0,         workspace, 10
binde = $mainMod SHIFT, 0,   movetoworkspace, 10
binde = $mainMod, F11,       workspace, 11
binde = $mainMod SHIFT, F11, movetoworkspace, 11

windowrulev2 = workspace 10, class:^(zen)$
windowrulev2 = workspace 11, class:^(vesktop)$
```

## Auditing a Hyprland config for deprecated options (0.57+)

When the user says the config has "deprecated code", do not grep the config
file for old-looking keys. Ask the running compositor.

**Scope: fix the reported deprecation, nothing else.** A deprecation removal
is a behaviour-preserving edit — the config must behave the same afterwards.
Anything else you turn up while auditing (migration gaps, dead files, stale
aliases, unrelated NixOS deprecations) is a *report*, not a task. Fixing it
without being asked changes the user's system on a topic they did not raise,
and on a live desktop that reads as "the agent broke my setup". Name what
you found and let them pick.

The signal that the scope has slipped: your diff touches files the request
never mentioned, or changes what the user *experiences* (window layout,
keybinds, animations) rather than just removing a warning.

1. **Ask the compositor, it is authoritative:**
   ```sh
   export HYPRLAND_INSTANCE_SIGNATURE=$(ls /run/user/1000/hypr/ | head -1)
   hyprctl deprecated-config   # "all good!" == clean
   hyprctl configerrors        # empty == parsed clean
   ```
   SSH shells do NOT inherit `HYPRLAND_INSTANCE_SIGNATURE`; without it
   `hyprctl` says "is hyprland running?".

2. **Confirm a deprecated option is truly dead before removing it.** An
   option defined in `ConfigValues.cpp` with a `.deprecationNotice` may still
   be consumed elsewhere. Control-test your grep: pick an option you KNOW is
   live (e.g. `dwindle:preserve_split`) and confirm it has a *second*
   reference in the consuming source file (e.g. `DwindleAlgorithm.cpp`). If
   your deprecated key only appears in `ConfigValues.cpp`, it is inert.
   ```sh
   SRC=$(nix build --no-link --print-out-paths nixpkgs#hyprland.src)
   grep -rn "dwindle:special_scale_factor" $SRC/src/
   ```
   Check the *value* before deleting: `hyprctl getoption dwindle:special_scale_factor`
   returned `float: 1.000000` == the default == no effect, so removal was
   behaviour-neutral. A non-default value (e.g. `0.8`) is a real behaviour
   change and needs a replacement, not a deletion.

3. **Replacing a removed option is not always possible.** `dwindle:special_scale_factor`
   had no runtime consumer in 0.57 at all. Upstream's answer (awtarchy PR #318)
   is a `hl.workspace_rule({ workspace = "special:magic", gaps_out = {...} })`
   that *approximates* the old scaled look with fixed pixels - not identical,
   and it does not scale with monitor size. If the old value was the default,
   just delete it.

4. **Cross-check every option key against 0.57's option table.** Extract
   `MS<...>("section:key"` from `ConfigValues.cpp` and diff against the keys
   your config sets. Nested struct options (`general:col.active_border`,
   `decoration:blur.enabled`) are dotted and will look "missing" to a naive
   grep - verify them with `hyprctl getoption <dotted.key>` instead.

5. **Report migration gaps between the old `.conf` and the new `.lua` — do not
   fill them.** Comments in the Lua file often say "see 'all-pseudo' below"
   for a rule that was never written, and the old `.conf` may have had
   `dwindle.pseudotile = true`. The gap is worth naming, but restoring it
   changes how every window lays out — a different change from removing a
   deprecation warning, and one that needs its own sign-off. Surface it as
   "the old config pseudo-tiled every window and the Lua config does not —
   want that restored?" Do not add the rule on your own initiative.

## Pitfalls

- **`hyprctl dispatch` is Lua in 0.55+, not the old dispatcher syntax.**
  `hyprctl dispatch dpms on` fails with
  `error: [string "return hl.dispatch(dpms on)"]:1: ')' expected near 'on'`.
  The 0.57 form is `hyprctl dispatch 'hl.dsp.dpms({action = "on"})'`.
  This bites `hypridle`'s `on-timeout` / `on-resume` / `after_sleep_cmd`,
  which run commands through `/bin/sh -c`. The quotes are load-bearing:
  unquoted, the shell eats the braces. Verify the exact command that will run:
  ```sh
  /bin/sh -c "hyprctl dispatch 'hl.dsp.dpms({action = \"on\"})'"
  ```
  Also verify the *generated* file, since Home Manager's `toHyprconf` does not
  quote values - a value containing `=` is fine, but check the rendered
  `.conf` and parse it with `hypridle -c <file> -v` to confirm hyprlang accepts it.

- **The box sleeps when idle and cannot be woken remotely.** The t480s
  suspends on its own. There is no wake-on-LAN configured and the FRITZ!Box
  API will not hand over the MAC for a magic packet, so a suspended t480s is
  unreachable until someone touches it. Do the analysis and the edits while
  it is awake; budget a long ping/SSH retry loop for the end. Tailscale
  `ping` does NOT wake it.

- **A config tree with no version control has no undo.** Before the first
  edit, make one: `git init`, commit the tree as it was found, tag it
  (`git tag original`), then make the change as a second commit. The user
  then gets a one-command revert (`git revert HEAD`, or
  `git reset --hard original`) instead of having to ask you to unpick your
  work. A timestamped copy of the tree is the fallback, but it cannot be
  diffed or cherry-picked, so prefer git whenever the tool is present.
  Recipe: `references/reverting-remote-config-changes.md`.

- **Reverting a config is three steps, not one: files, deploy, live state.**
  Restoring the file does not undo what the compositor already applied. A
  window rule is evaluated at window creation, so windows opened while the
  rule was live keep its effects after the rule is gone — a pseudo-tiled
  window stays content-sized and centred in its tile. After restoring the
  files: redeploy (`nixos-rebuild switch`), `hyprctl reload`, then check the
  live geometry of the windows that were open during the change and reset
  any state the restored config does not produce.

- **The flake output is `nixosConfigurations.main`, not the hostname.**
  `nixos-rebuild switch --flake ~/nixos` resolves `nixosConfigurations.t480s`
  and fails; `--flake ~/nixos#main` is correct. Plain `~/nixos#nixosConfigurations.main`
  also fails - nixos-rebuild wraps the attr for you.

- **`nh os switch --ask` is rejected** by nh 4.4.2 ("unrecognised flag
  '--ask'"); the flag is `-a`. There is no `--hostname` flag. But this flake
  has no `homeConfigurations` output at all (home-manager is embedded in the
  NixOS module), so `nh` cannot drive it - use `nixos-rebuild` and let
  `home-manager.users.ben` activate as part of the switch.

- **`nixos-rebuild build` does not activate.** Use `switch` to make the
  change live, then `hyprctl reload` to re-read the compositor config.

- **`.conf` vs `.lua` drift.** Hyprland 0.55+ prefers `.lua`. If `wayland-apps.nix`
  only symlinks `.lua`, the `.conf` is an orphaned spec-of-record that nothing
  loads - editing it changes nothing. Edit the `.lua` (the live file), and
  delete the `.conf` once you have confirmed it is not symlinked and no
  `.nix` file references it. Editing the wrong file silently fails.

- **`hl.dsp.window.*` takes ONE selector key: `window`.** Not `class`, not
  `address`. The key is `window`, the value is a selector string:
  ```sh
  hyprctl dispatch 'hl.dsp.window.kill({window="class:foo"})'
  hyprctl dispatch 'hl.dsp.window.kill({window="address:0x55d3..."})'
  ```
  Passing `{class="foo"}` is silently ignored - the dispatcher falls back to
  the FOCUSED window and closes *that* instead. I closed the user's own
  Hermes window this way during cleanup. If a test-close reports `ok` but the
  target window is still there, the selector key is wrong.

- **Verify a window rule actually fires with a loud probe, not geometry.**
  `hl.window_rule({name="probe", match={class=".*"}, float=true})` then spawn a
  window of that class: `floating=True` in `hyprctl clients -j` proves the
  match expression fires. Geometry alone is ambiguous because pseudo windows
  are content-sized and centered in their tile, which can look like a split.
  `pseudo` has no field in the clients JSON - `pseudo=n/a` in your own parse
  means the key does not exist in 0.57, not that the rule failed.

- **`hyprctl eval` / `hyprctl repl` run Lua in the live compositor.** This is
  the fastest way to introspect: `hl.get_windows()`, `hl.dsp`, `hl.version`.
  `hyprctl repl "code"` prints the result; `hyprctl eval "code"` returns
  `ok`. `hl.dsp.focus` is a FUNCTION (`{window="class:x"}`), while
  `hl.dsp.window` is a TABLE of dispatcher functions.

- **Runtime rules via `hyprctl eval` persist in the compositor, not the file.**
  They live in `m_luaWindowRules` and survive until a reload. `hyprctl reload`
  calls `m_luaWindowRules.clear()` and re-reads the Lua config, so it is the
  way to undo test rules. A rule re-declared with the same name is REUSED, not
  replaced - so `hl.window_rule({name="x", enabled=false})` toggles the
  existing rule, and re-declaring without the `match` keeps the old match.

- **A pseudo window is centered in its tile, not full-bleed.** Pseudo sizes
  the window to `m_pseudoSize` (its content size) and centers it:
  `calcPos = calcPos + (calcSize - m_pseudoSize) / 2`. So the window sits
  inset with gaps on both sides. A window that FILLS its tile is NOT pseudo.

- **`dwindle:pseudotile` no longer exists in 0.57.** `ConfigValues.cpp` has no
  `pseudotile` key at all - it was removed, not deprecated (so it never
  shows up in `hyprctl deprecated-config`). The replacement is the per-window
  `pseudo` rule effect (`WINDOW_RULE_EFFECT_PSEUDO`), applied at window
  creation via `m_target->setPseudo(static_.pseudo.value_or(...))` in
  `src/desktop/view/window/Window.cpp`.

- **"semi fullscreen" = `FSMODE_MAXIMIZED`, not fullscreen.** In the clients
  JSON, `fullscreen` is an enum: `0 = NONE`, `1 = MAXIMIZED`, `2 = FULLSCREEN`.
  MAXIMIZED fills the workspace but leaves reserved areas (top bar) visible;
  FULLSCREEN covers everything. `fullscreenClient` is the mode the CLIENT
  asked for - if that is `1`, the app requested it, so look at the app, not
  at Hyprland.

- **Kitty restores "maximized" from its own state file.** `~/.cache/kitty/main.json`
  holds `{"window-size": [...], "window-state": "maximized"}` and kitty
  re-applies it on every launch (`remember_window_size yes` in
  `terminal.nix`). Symptom: every new terminal opens filling the workspace
  while the top bar stays visible; toggling real fullscreen and back
  clears it. Fix: delete `~/.cache/kitty/main.json`. To stop it recurring,
  use a window rule with `suppress_event = "maximize"`.

- **Diagnosing "why does this window look wrong": read the client's own
  state files before touching Hyprland config.** Check
  `~/.cache/<app>/`, `~/.config/<app>/`, and `~/.local/state/<app>/`.
  A compositor config that is byte-identical to the original can still
  show new behaviour when the app changed its own saved state.
- **Zen Browser: `StartupWMClass=zen`, binary `zen`.** Many configs refer to
  `class:^(zen-browser)$` or `$browser = zen-browser` (does not exist). This
  is silently broken — `binde = $mainMod, B, exec, zen-browser` produces no
  error, just nothing. Always check the live class with `hyprctl clients -j`.
- **Vesktop: class is `vesktop` (lowercase).** `.desktop`'s `StartupWMClass=Vesktop`
  is a hint, not authoritative. Electron sets `class` from `app.getName()`.
  Use `hyprctl clients -j` to confirm.
- **brightnessctl udev rule is per-package.** It lives at
  `<store>/lib/udev/rules.d/90-brightnessctl.rules` inside `pkgs.brightnessctl`
  and only gets installed when that package is in `services.udev.packages`. No
  package = no rule = perms stay at `644 root:root`.
- **udev `ACTION=="add"` doesn't re-fire for existing devices.** Triggering
  with `udevadm trigger --action=add` often does nothing for backlight devices
  that were attached before udev saw them. Fix the live sysfs perms manually
  with `chgrp video / chmod g+w`, and rely on the udev rule only for next boot.
- **`hyprctl dispatch workspace N` via SSH fails Lua-parse on numbers.** This
  is cosmetic (`error: ')' expected near '10'`) but the dispatch still works.
  Don't waste time debugging the error string; check `hyprctl activeworkspace`.
- **`hyprctl binds -j` shows `dispatcher: __lua, arg: <number>` for all
  Lua-configured binds.** That's the shape of Hyprland 0.55+ Lua binds; not a
  sign anything's wrong. To verify they ACTUALLY work, trigger the underlying
  command directly (`wpctl set-volume`, `brightnessctl set`) and then
  functional-test by sending a key event — not by reading `arg`.
- **Window rules don't migrate existing windows.** Open apps stay where they
  are until you close and reopen them. To verify a rule fires, launch a fresh
  instance and check its workspace.
- **SSH-launched GUI apps need `WAYLAND_DISPLAY=wayland-1` + `DISPLAY=:0`** (or
  the actual `wayland-N` from `ls /run/user/<uid>/`). Without these, GUI
  processes fail with "no DISPLAY" before they ever reach the compositor.

## Verification

- `hyprctl clients -j` confirms the live config actually loaded.
- `brightnessctl set +10% && brightnessctl get` shows brightness moved
  (proves udev rule + user group membership).
- `wpctl set-volume @DEFAULT_AUDIO_SINK@ 5%+ && wpctl get-volume ...`
  shows volume moved.
- Launching the target app fresh lands it on the configured workspace.
- After a deploy, `hyprctl reload` returns `ok` with no Lua errors in
  `~/.local/share/hyprland/hyprland.log` (or wherever `hyprland.log` is).
