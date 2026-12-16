{ lib, ... }: {
  imports = [ ./hardware.nix ./services.nix ];
  networking.hostName = "david-server";
  cache.autoLogin = lib.mkDefault true;
  cache.neverSleep = true;
  cache.broadcomStatic = true;
  system.stateVersion = "26.11";
}
