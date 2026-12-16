{ config, pkgs, lib, ... }:
let
  user = config.cache.user;
  power = pkgs.writeShellApplication {
    name = "cache-power";
    runtimeInputs = [ pkgs.fuzzel pkgs.systemd ];
    text = ''
      choice=$(printf 'Lock\nLog out\nRestart\nShut down\n' | fuzzel --dmenu --prompt 'Power  ' --lines 4) || exit 0
      case "$choice" in
        Lock) hyprlock -c /etc/xdg/hypr/hyprlock.conf ;;
        "Log out") uwsm stop ;;
        Restart) systemctl reboot ;;
        "Shut down") systemctl poweroff ;;
      esac
    '';
  };
  screenshot = pkgs.writeShellApplication {
    name = "cache-screenshot";
    runtimeInputs = [ pkgs.grim pkgs.slurp pkgs.wl-clipboard pkgs.libnotify pkgs.coreutils ];
    text = ''
      mkdir -p "$HOME/Pictures/Screenshots"
      file="$HOME/Pictures/Screenshots/$(date +%Y-%m-%d_%H-%M-%S).png"
      if [ "''${1:-}" = area ]; then grim -g "$(slurp)" "$file"; else grim "$file"; fi
      wl-copy < "$file"
      notify-send "Screenshot saved" "$file"
    '';
  };
  clipboard = pkgs.writeShellApplication {
    name = "cache-clipboard";
    runtimeInputs = [ pkgs.cliphist pkgs.fuzzel pkgs.wl-clipboard ];
    text = "cliphist list | fuzzel --dmenu --prompt 'Clipboard  ' | cliphist decode | wl-copy";
  };
in {
  imports = [ ./peripherals.nix ./nvidia.nix ./launcher.nix ./store.nix ./theme.nix ./welcome.nix ];

  programs.hyprland = { enable = true; withUWSM = true; };
  programs.hyprlock.enable = true;
  programs.dconf.enable = true;
  hardware.graphics.enable = true;
  services.pipewire = { enable = true; alsa.enable = true; pulse.enable = true; };
  security.rtkit.enable = true;
  services.blueman.enable = true;
  services.udisks2.enable = true;
  services.upower.enable = true;
  services.gnome.gnome-keyring.enable = true;
  services.gnome.evolution-data-server.enable = true; # calendar, contacts, reminders
  services.gvfs.enable = true;
  services.printing.enable = true;
  boot.plymouth.enable = true;
  boot.kernelParams = [ "quiet" ];

  # login screen; machines with cache.autoLogin go straight to the desktop once
  services.displayManager.regreet = {
    enable = true;
    theme = { name = "adw-gtk3-dark"; package = pkgs.adw-gtk3; };
    settings.GTK.application_prefer_dark_theme = true;
  };
  services.greetd.settings.initial_session = lib.mkIf config.cache.autoLogin {
    command = "uwsm start -e -D Hyprland hyprland-uwsm.desktop";
    inherit user;
  };

  systemd.packages = [ pkgs.hyprpolkitagent ];

  environment.etc."xdg/hypr/hyprland.lua".source = ../desktop/hyprland.lua;
  environment.etc."xdg/hypr/hypridle.conf".source = ../desktop/hypridle.conf;
  environment.etc."xdg/hypr/hyprlock.conf".source = ../desktop/hyprlock.conf;
  environment.etc."xdg/waybar/config.jsonc".source = ../desktop/waybar.jsonc;
  environment.etc."xdg/waybar/style.css".source = ../desktop/waybar.css;
  environment.systemPackages = [ power screenshot clipboard ] ++ (with pkgs; [
    waybar nwg-dock-hyprland fuzzel mako swaybg swayosd hypridle hyprpolkitagent
    brightnessctl playerctl networkmanagerapplet pavucontrol udiskie cliphist wl-clipboard
    libnotify xdg-user-dirs adw-gtk3 adwaita-icon-theme glib gsettings-desktop-schemas
  ]);
  fonts.packages = with pkgs; [ inter noto-fonts noto-fonts-color-emoji nerd-fonts.jetbrains-mono ];
}
