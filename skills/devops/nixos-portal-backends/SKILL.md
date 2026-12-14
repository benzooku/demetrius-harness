---
name: nixos-portal-backends
description: Use when XDG portal save dialogs never open on NixOS.
---

# NixOS XDG portal backend routing

## Symptom

File save dialogs never appear. Browser "Save Page As" (Ctrl+S), PDF viewer
download button, and any GTK app "Save as" do nothing at all - no error, no
window, no download. Reading a PDF in the browser works fine.

This is NOT a download-path problem. Do not start with `browser.download.dir`
in `about:config`; that causes a different symptom (file saves to the wrong
place or silently to disk, not a missing picker).

## Root cause

`xdg-desktop-portal` picks a backend per interface from `portals.conf`.
The NixOS module writes these:

- `xdg.portal.config.common` -> `/etc/xdg/xdg-desktop-portal/portals.conf`
- `xdg.portal.config.<desktop>` -> `/etc/xdg/xdg-desktop-portal/<desktop>-portals.conf`

For `XDG_CURRENT_DESKTOP=Hyprland` the `<desktop>` file wins.

`default = [ "*" ]` means "use the first portal implementation found, in
lexicographical order". With `xdg-desktop-portal-gnome` installed that
resolves to `gnome`, which implements only `Settings`. Every `FileChooser`
call then fails:

```
Backend call failed: No such interface "org.freedesktop.impl.portal.FileChooser"
on object at path /org/freedesktop/portal/desktop
```

The picker silently never opens. `xdg-desktop-portal-gnome` is a poor fit
anyway - it needs `gnome-shell` and without it exports almost nothing.

## Fix

Route each interface explicitly. Only the gtk backend implements `FileChooser`.

```nix
xdg.portal = {
  enable = true;
  extraPortals = with pkgs; [
    xdg-desktop-portal-hyprland
    xdg-desktop-portal-gtk
  ];
  config.hyprland = {
    default = [ "gtk" ];
    "org.freedesktop.impl.portal.ScreenCast" = [ "hyprland" ];
    "org.freedesktop.impl.portal.Screenshot" = [ "hyprland" ];
    "org.freedesktop.impl.portal.GlobalShortcuts" = [ "hyprland" ];
    "org.freedesktop.impl.portal.InputCapture" = [ "hyprland" ];
  };
  config.common.default = [ "gtk" ];
};
```

The hyprland backend only implements `GlobalShortcuts`, `InputCapture`,
`ScreenCast`, `Screenshot`. Everything else goes to gtk.

Note the interface key spelling: `Screenshot` (lowercase `h`), not
`ScreenShot`.

## Diagnose on a live box

```bash
# which backends are registered, and which implement FileChooser
busctl --user list | grep impl.portal
for b in gtk gnome hyprland; do
  echo "-- $b"; busctl --user introspect \
    org.freedesktop.impl.portal.desktop.$b /org/freedesktop/portal/desktop \
    | grep -iE "filechooser|interface -"
done

# reproduce the failure without a GUI
gdbus call --session --dest org.freedesktop.portal.Desktop \
  --object-path /org/freedesktop/portal/desktop \
  --method org.freedesktop.portal.FileChooser.OpenFile "" "{}" "{}"

# the real error shows up in the journal
journalctl --user --since "-1 min" | grep -i portal
```

A healthy call returns an object path like
`(/org/freedesktop/portal/desktop/request/1_188/t,)` and spawns an
`xdg-desktop-portal-gtk` window. A broken call returns the same path but
logs `No such interface` and opens no window.

## Over SSH, hyprctl needs the instance signature

```bash
export HYPRLAND_INSTANCE_SIGNATURE=0aa6745f705f2c4b0a5004eb019ef76e5bbdb426_1794050133_1925884797
export WAYLAND_DISPLAY=wayland-1
hyprctl clients
```

Get the real value from `/run/user/1000/hypr/` if it differs.

Hyprland 0.57 `hyprctl dispatch` is lua-only and rejects the old syntax:
`hyprctl eval 'hl.dsp.window.close("0xADDR")'` works, plain
`hyprctl dispatch closewindow address:0xADDR` does not.

## Applying

```bash
cd ~/nixos && git add nix/hyprland.nix
git -c user.name="the user the user" -c user.email="you@example.com" commit -m "..."
printf '%s\n' "$SUDO_PW" | sudo -S nixos-rebuild switch --flake ~/nixos#main
```

Commit as `Your Name <you@example.com>` - subagent shells drift to other
identities.

After the switch, `systemctl --user restart xdg-desktop-portal.service` to
reload the new config. It is not needed after a fresh login.

## Verified fix

<host>, commit `570df1c` in `~/nixos` (2026-11-09): the `default = [ "*" ]`
plus `xdg-desktop-portal-gnome` combination was silently breaking every file
save dialog. Confirmed by reproducing the `FileChooser` failure with `gdbus`
before the change and getting a real `xdg-desktop-portal-gtk` window after it.
