# The CACHE USB stick. It boots straight into the graphical installer on tty1; Ctrl+Alt+F2 gives a
# console where `cache-install` is the text installer. Both use scripts/install.sh.
{ pkgs, lib, modulesPath, self, disko, ... }:
let
  app = (import ../lib/pyapp.nix { inherit pkgs; }) {
    name = "cache-installer";
    src = ../apps/installer;
    comment = "Install CACHE";
    extraInputs = with pkgs; [ adwaita-icon-theme librsvg ];
    runtimeDeps = with pkgs; [ networkmanager curl pciutils systemd ];
  };
  # nix, nixos-install, nixos-enter and nixos-generate-config come from the live system
  engine = pkgs.writeShellScriptBin "cache-install" ''
    export PATH=${lib.makeBinPath (with pkgs; [ coreutils util-linux jq git curl gawk cryptsetup kbd ckbcomp networkmanager ])}:/run/wrappers/bin:/run/current-system/sw/bin:$PATH
    ${builtins.readFile ../scripts/install.sh}
  '';
  kiosk = pkgs.writeShellScript "cache-kiosk" ''
    export PATH=${lib.makeBinPath [ pkgs.coreutils pkgs.cage ]}:$PATH
    ${builtins.readFile ./kiosk.sh}
  '';
in {
  imports = [ "${modulesPath}/installer/cd-dvd/installation-cd-minimal.nix" ../modules/drivers.nix ];

  # drivers.nix reads this; the rest of CACHE's options are not needed on the stick
  options.cache.broadcomStatic = lib.mkOption { type = lib.types.bool; default = false; };

  config = {
    nix.settings.experimental-features = [ "nix-command" "flakes" ];
    # what an installed system is built from: no tests, no machine-specific extras
    environment.etc."cache".source = builtins.path {
      name = "cache-source";
      path = self;
      filter = path: _type: !(builtins.elem (baseNameOf path) [ "tests" "extras" "__pycache__" ".git" ]);
    };
    environment.systemPackages = [
      pkgs.git
      pkgs.jq
      pkgs.adwaita-icon-theme # symbolic icons on the installer pages
      pkgs.librsvg
      disko.packages.x86_64-linux.disko
      app
      engine
    ];

    system.nixos.distroName = "CACHE";
    # scripts/install.sh refuses to erase a drive carrying this label
    isoImage.volumeID = lib.mkForce "CACHE_INSTALL";

    networking.networkmanager.enable = true;
    zramSwap.enable = true; # evaluating the system happens in memory

    # never sleep halfway through an installation
    services.logind.settings.Login = { HandleLidSwitch = "ignore"; HandleLidSwitchExternalPower = "ignore"; };
    systemd.sleep.settings.Sleep = { AllowSuspend = "no"; AllowHibernation = "no"; AllowHybridSleep = "no"; AllowSuspendThenHibernate = "no"; };

    # the minimal image turns fonts, icons and file types off; the graphical installer needs them
    fonts.fontconfig.enable = lib.mkForce true;
    fonts.packages = with pkgs; [ inter noto-fonts dejavu_fonts ];
    fonts.fontconfig.defaultFonts = { sansSerif = [ "Inter" "Noto Sans" ]; monospace = [ "DejaVu Sans Mono" ]; };
    xdg.icons.enable = lib.mkForce true;
    xdg.mime.enable = lib.mkForce true;

    services.cage = {
      enable = true;
      user = "nixos"; # passwordless sudo and the networkmanager group, from the NixOS image
      program = "${app}/bin/cache-installer";
      # draw in software, so it also works in virtual machines and on unusual graphics cards
      environment = { WLR_RENDERER = "pixman"; WLR_NO_HARDWARE_CURSORS = "1"; GSK_RENDERER = "cairo"; GTK_A11Y = "none"; };
    };
    systemd.services."cage-tty1".serviceConfig = {
      ExecStart = lib.mkForce "${kiosk} ${app}/bin/cache-installer";
      Restart = "always";
      RestartSec = 3;
    };

    services.getty.helpLine = lib.mkForce ''

      Text installer: type cache-install    Wi-Fi: nmtui    Graphical installer: Ctrl+Alt+F1
    '';
  };
}
