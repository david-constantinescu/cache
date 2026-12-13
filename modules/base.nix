{ config, pkgs, lib, ... }: {
  imports = [ ./options.nix ./cli.nix ./drivers.nix ./disk.nix ./updates.nix ];

  nix.settings.experimental-features = [ "nix-command" "flakes" ];
  nix.gc = { automatic = true; dates = "weekly"; options = "--delete-older-than 30d"; };
  nixpkgs.config.allowUnfree = true;
  system.stateVersion = lib.mkDefault "26.11";
  system.nixos.distroName = "CACHE";

  # Compatibility: run ordinary Linux binaries, Flatpaks, AppImages, other distros
  programs.nix-ld.enable = true;
  services.envfs.enable = true;
  services.flatpak.enable = true;
  systemd.services.cache-flathub = {
    description = "Add the Flathub app repository";
    wantedBy = [ "multi-user.target" ];
    after = [ "network-online.target" ];
    wants = [ "network-online.target" ];
    path = [ pkgs.flatpak ];
    script = "flatpak remote-add --system --if-not-exists flathub https://dl.flathub.org/repo/flathub.flatpakrepo";
    serviceConfig = { Type = "oneshot"; Restart = "on-failure"; RestartSec = 60; };
  };
  xdg.portal = { enable = true; extraPortals = [ pkgs.xdg-desktop-portal-gtk ]; config.common.default = lib.mkDefault [ "gtk" ]; };
  programs.appimage = { enable = true; binfmt = true; };
  virtualisation.podman = { enable = true; dockerCompat = true; };

  users.users.${config.cache.user} = {
    isNormalUser = true;
    description = config.cache.fullName;
    extraGroups = [ "wheel" "networkmanager" "dialout" "video" "audio" "podman" ];
    linger = true; # user services run without a login
    openssh.authorizedKeys.keys = config.cache.sshKeys;
  };

  networking.networkmanager.enable = true;
  time.timeZone = config.cache.timeZone;
  i18n.defaultLocale = config.cache.locale;
  services.xserver.xkb.layout = config.cache.keyboard;
  console.useXkbConfig = true;
  environment.systemPackages = with pkgs; [ git curl rsync htop btop distrobox tmux ffmpeg nodejs python3 uv jq ];
}
