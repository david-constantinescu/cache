# The server edition has no GUI: a text menu at the first sign-in, and "cache-setup" after that.
{ config, pkgs, lib, ... }:
let
  setup = pkgs.writeShellApplication {
    name = "cache-setup";
    # sudo, cache-helper, tailscale, nmtui and timedatectl come from the system
    runtimeInputs = with pkgs; [ coreutils gnugrep gnused jq curl openssh iproute2 ];
    text = builtins.readFile ../scripts/firstboot-server.sh;
  };
in {
  config = lib.mkIf (!config.programs.hyprland.enable) {
    environment.systemPackages = [ setup ];
    # login shells only (not tmux panes), at a real terminal, for the machine's own user
    environment.loginShellInit = ''
      case $- in
        *i*)
          if [ -t 0 ] && [ -t 1 ] && [ -z "''${TMUX:-}" ] && [ "$(id -un)" = ${lib.escapeShellArg config.cache.user} ]; then
            ${setup}/bin/cache-setup --login
          fi ;;
      esac
    '';
  };
}
