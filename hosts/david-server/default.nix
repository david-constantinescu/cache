{ ... }: {
  imports = [ ./hardware.nix ./services.nix ];
  networking.hostName = "david-server";
  cache.disk = "/dev/sda";
  cache.autoLogin = true;
  cache.neverSleep = true;
  cache.broadcomStatic = true;
  system.stateVersion = "26.11";
}
