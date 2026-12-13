{ config, lib, ... }: {
  imports = [ ./server-welcome.nix ];
  services.openssh = { enable = true; settings.PasswordAuthentication = false; settings.PermitRootLogin = "no"; };
  services.tailscale.enable = true;
  services.fstrim.enable = true;
  # machines that serve things must never fall asleep; ordinary desktops and laptops may
  systemd.sleep.settings.Sleep = lib.mkIf config.cache.neverSleep { AllowSuspend = "no"; AllowHibernation = "no"; AllowHybridSleep = "no"; AllowSuspendThenHibernate = "no"; };
  services.logind.settings.Login = lib.mkIf config.cache.neverSleep { HandleLidSwitch = "ignore"; HandleLidSwitchExternalPower = "ignore"; };
}
