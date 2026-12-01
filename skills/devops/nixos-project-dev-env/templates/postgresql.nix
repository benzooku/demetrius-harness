# Postgres module for a project dev environment on NixOS.
#
# Drop this into the flake (e.g. nix/postgresql.nix) and import it from
# the system configuration. It covers what a Phoenix dev/test config
# expects: TCP on localhost, a password-free loopback, and the
# databases declared up front so the box is usable without the repo
# checked out.

{ config, pkgs, lib, ... }:
{
  services.postgresql = {
    enable = true;

    # Pin the version. Unpinned, NixOS picks the version for the host's
    # system.stateVersion, which can be a major jump above what the
    # project targets and what CI runs.
    package = pkgs.postgresql_16;

    # Databases the project's dev + test configs expect. Change the
    # names to match config/dev.exs and config/test.exs.
    # `mix ecto.create` makes these too, but declaring them keeps the
    # box usable without the repo.
    ensureDatabases = [
      "myproject_dev"
      "myproject_test"
    ];

    # Raw pg_hba.conf snippet, inserted ABOVE the module defaults so
    # local TCP becomes password-free. Loopback only, so nothing
    # off-box can reach Postgres unauthenticated.
    #
    # Note: these lines create EMPTY databases. The schema still needs
    # `mix ecto.migrate`.
    authentication = ''
      host all all 127.0.0.1/32 trust
      host all all ::1/128      trust
    '';
  };
}
