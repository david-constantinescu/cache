# The CACHE USB stick: a live CACHE desktop with "Install CACHE" open on it, like the live images of
# Fedora or Ubuntu. If the desktop cannot start on a computer, the installer comes up alone in a
# minimal screen (kiosk.sh), and Ctrl+Alt+F2 always gives a console with `cache-install`.
{ config, pkgs, lib, modulesPath, self, disko, ... }:
let
  appId = "com.softhoarders.CacheInstaller"; # the window's id, so the dock shows the right icon
  app = ((import ../lib/pyapp.nix { inherit pkgs; }) {
    name = "cache-installer";
    src = ../apps/installer;
    desktopName = "Install CACHE";
    comment = "Put CACHE on this computer";
    inherit appId;
    icon = "cache-installer";
    extraInputs = with pkgs; [ adwaita-icon-theme librsvg ];
    runtimeDeps = with pkgs; [ networkmanager curl pciutils systemd ];
  }).overrideAttrs (old: {
    installPhase = old.installPhase + ''
      install -Dm644 ${./icon.svg} $out/share/icons/hicolor/scalable/apps/cache-installer.svg
    '';
  });
  # nix, nixos-install, nixos-enter and nixos-generate-config come from the live system
  engine = pkgs.writeShellScriptBin "cache-install" ''
    export PATH=${lib.makeBinPath (with pkgs; [ coreutils util-linux jq git curl gawk cryptsetup kbd ckbcomp networkmanager ])}:/run/wrappers/bin:/run/current-system/sw/bin:$PATH
    ${builtins.readFile ../scripts/install.sh}
  '';
  kiosk = pkgs.writeShellScript "cache-kiosk" ''
    export PATH=${lib.makeBinPath [ pkgs.coreutils pkgs.cage ]}:$PATH
    # draw in software, so it also works where the desktop could not start
    export WLR_RENDERER=pixman WLR_NO_HARDWARE_CURSORS=1 GSK_RENDERER=cairo GTK_A11Y=none
    ${builtins.readFile ./kiosk.sh}
  '';
  session = pkgs.writeShellScript "cache-live-session" ''
    started=$SECONDS
    uwsm start -e -D Hyprland hyprland-uwsm.desktop
    # a desktop that ends almost at once never came up: show the installer on its own
    if (( SECONDS - started < 90 )); then exec ${kiosk} ${app}/bin/cache-installer; fi
  '';
in {
  imports = [
    "${modulesPath}/installer/cd-dvd/installation-cd-base.nix"
    ../modules/options.nix
    ../modules/drivers.nix
    ../modules/desktop.nix
  ];
  # a live system lives in memory: nothing to install apps into, and no first-boot guide
  disabledModules = [ ../modules/store.nix ../modules/welcome.nix ];

  nix.settings.experimental-features = [ "nix-command" "flakes" ];
  nixpkgs.config.allowUnfree = true;

  cache.user = "nixos"; # passwordless sudo and the networkmanager group, from the NixOS image
  cache.autoLogin = true;
  services.greetd.settings.initial_session.command = lib.mkForce "${session}";

  # what an installed system is built from: no tests, no machine-specific extras
  environment.etc."cache".source = builtins.path {
    name = "cache-source";
    path = self;
    filter = path: _type: !(builtins.elem (baseNameOf path) [ "tests" "extras" "__pycache__" ".git" "local" ]);
  };
  environment.etc."cache-live".text = "live\n";

  # just enough to try the desktop; the installed system gets the full set of apps
  programs.firefox = { enable = true; package = pkgs.firefox-devedition; };
  environment.systemPackages = [
    pkgs.git
    pkgs.jq
    pkgs.nautilus
    pkgs.ptyxis
    pkgs.gnome-text-editor
    disko.packages.x86_64-linux.disko
    app
    engine
  ];

  system.nixos.distroName = "CACHE";
  networking.hostName = "cache-live";
  networking.networkmanager.enable = true;
  networking.wireless.enable = lib.mkForce false; # NetworkManager handles Wi-Fi
  zramSwap.enable = true; # evaluating the system happens in memory

  # never sleep halfway through an installation
  services.logind.settings.Login = { HandleLidSwitch = "ignore"; HandleLidSwitchExternalPower = "ignore"; };
  systemd.sleep.settings.Sleep = { AllowSuspend = "no"; AllowHibernation = "no"; AllowHybridSleep = "no"; AllowSuspendThenHibernate = "no"; };

  image.baseName = lib.mkForce "cache-live-${config.system.nixos.release}-x86_64";
  # scripts/install.sh refuses to erase a drive carrying this label
  isoImage.volumeID = lib.mkForce "CACHE_INSTALL";
  # much quicker to build than the default, and quicker to run from a stick
  isoImage.squashfsCompression = "zstd -Xcompression-level 6";

  services.getty.helpLine = lib.mkForce ''

    Text installer: type cache-install    Wi-Fi: nmtui
  '';
}
