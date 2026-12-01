# Chrome staged for Playwright's `channel: "chrome"` on NixOS.
#
# Playwright does NOT search $PATH for the "chrome" channel — it
# resolves a fixed list of absolute paths, and on Linux the first entry
# is /opt/google/chrome/chrome. A browser on $PATH is invisible to it.
#
# The link must target the nixpkgs WRAPPER script
# (bin/google-chrome-stable), not the raw store binary: the wrapper
# sets LD_LIBRARY_PATH / XDG_DATA_DIRS / CHROME_WRAPPER and then execs
# share/google/chrome/google-chrome. The raw binary cannot locate its
# own .pak / .so files and dies on launch.
#
# Drop this into the flake (e.g. nix/chrome-e2e.nix) and import it from
# the system configuration.

{ config, pkgs, lib, ... }:
{
  environment.systemPackages = with pkgs; [
    google-chrome
  ];

  systemd.tmpfiles.rules = [
    # Drop a previous symlink-to-store-dir, if present, so the
    # directory below can be created.
    "r /opt/google/chrome - - - -"

    "d /opt/google/chrome 0755 root root -"
    "L /opt/google/chrome/chrome - - - - ${pkgs.google-chrome}/bin/google-chrome-stable"

    # The path the project docs tend to refer to.
    "L /usr/bin/google-chrome - - - - ${pkgs.google-chrome}/bin/google-chrome-stable"
  ];
}
