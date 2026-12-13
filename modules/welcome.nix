# The first-boot guide (desktop). Hyprland starts it with --if-first-run.
{ pkgs, ... }:
let
  pyApp = import ../lib/pyapp.nix { inherit pkgs; };
in {
  environment.systemPackages = [
    (pyApp {
      name = "cache-welcome";
      src = ../apps/welcome;
      desktopName = "Welcome guide";
      comment = "Set up CACHE and learn your way around";
      categories = [ "System" ];
    })
  ];
}
