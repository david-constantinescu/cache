# Per-machine settings. The installer writes local/machine.json and local/hardware.nix.
{ config, lib, ... }:
let
  file = ../local/machine.json;
  m = if builtins.pathExists file then builtins.fromJSON (builtins.readFile file) else { };
  hw = ../local/hardware.nix;
  str = default: description: lib.mkOption { type = lib.types.str; inherit default description; };
  bool = default: description: lib.mkOption { type = lib.types.bool; inherit default description; };
in {
  imports = lib.optional (builtins.pathExists hw) hw;

  options.cache = {
    user = str (m.user or "david") "The main user";
    fullName = str (m.fullName or "David") "Their display name";
    # no real device as a default: formatting must always name one
    disk = str (m.disk or "/dev/disk/by-id/CACHE-NO-DISK-CHOSEN") "Disk the installer erases";
    encrypt = bool (m.encrypt or false) "Encrypt the disk with LUKS";
    timeZone = str (m.timeZone or "Europe/Bucharest") "";
    locale = str (m.locale or "en_US.UTF-8") "";
    keyboard = str (m.keyboard or "us") "XKB layout";
    autoLogin = bool false "Start the desktop without a login screen";
    neverSleep = bool false "Never suspend, ignore the lid";
    autoUpdate = bool (m.autoUpdate or true) "Upgrade automatically";
    nvidia = bool (m.nvidia or false) "NVIDIA's proprietary driver";
    broadcomStatic = bool false "This machine always uses the Broadcom wl driver";
    accent = str (m.accent or "#7DDB3B") "Default accent colour";
    sshKeys = lib.mkOption {
      type = lib.types.listOf lib.types.str;
      default = [ "ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAICTtPvP7fxLL6nET+//5fwhP0xETj2K9ntpnMxgqqsng" ];
    };
  };

  config = {
    # what was chosen for this computer wins over a preset machine's lib.mkDefault
    networking.hostName = lib.mkIf (m ? hostName) (lib.mkForce m.hostName);
    cache.autoLogin = lib.mkIf (m ? autoLogin) m.autoLogin;
    environment.etc."xdg/cache/theme.json".text = builtins.toJSON { accent = config.cache.accent; mode = "dark"; wallpaper = null; };
    environment.etc."cache-keyboard".text = config.cache.keyboard;
  };
}
