# Dark theme in any accent colour (cache-theme) and the Settings app (cache-settings)
{ config, pkgs, lib, ... }:
let
  pyapp = import ../lib/pyapp.nix { inherit pkgs; };
  appId = "com.softhoarders.cache.Settings";

  # the default wallpaper in the machine's accent colour, dark and light
  wallpapers = pkgs.runCommand "cache-wallpapers" { } ''
    ${pkgs.python3}/bin/python3 ${../apps/theme/wallpaper.py} \
      --out $out/share/backgrounds/cache --accent ${lib.escapeShellArg config.cache.accent}
  '';

  theme = pyapp {
    name = "cache-theme";
    src = ../apps/theme;
    extraInputs = [ pkgs.gsettings-desktop-schemas (lib.getLib pkgs.dconf) ]; # for `gsettings` to save
    runtimeDeps = [ pkgs.glib pkgs.swaybg ];
    wrapperArgs = [
      "--set" "CACHE_WALLPAPER_DIR" "${wallpapers}/share/backgrounds/cache"
      "--set" "CACHE_DOCK_DEFAULT_STYLE" "${pkgs.nwg-dock-hyprland}/share/nwg-dock-hyprland/style.css"
    ];
  };

  settingsItem = pkgs.makeDesktopItem {
    name = appId; # same as the window's app id, so the dock shows the right icon
    desktopName = "Settings";
    comment = "Change how CACHE looks and works";
    exec = "cache-settings";
    icon = appId;
    startupWMClass = appId;
    categories = [ "Settings" ];
    keywords = [ "theme" "color" "wallpaper" "wifi" "bluetooth" "sound" "display" "keyboard" "timezone" "update" ];
  };

  settings = (pyapp {
    name = "cache-settings";
    src = ../apps/settings;
    runtimeDeps = [ theme pkgs.pulseaudio ]; # pactl, for the sound page
    wrapperArgs = [ "--set" "CACHE_XKB_RULES" "${pkgs.xkeyboard-config}/share/X11/xkb/rules/evdev.lst" ];
  }).overrideAttrs (_: {
    postInstall = ''
      mkdir -p $out/share/applications $out/share/icons/hicolor/scalable/apps
      cp ${settingsItem}/share/applications/*.desktop $out/share/applications/
      cp ${../apps/settings/icon.svg} $out/share/icons/hicolor/scalable/apps/${appId}.svg
    '';
  });
in {
  environment.systemPackages = [
    theme
    settings
    pkgs.nwg-displays # Settings, Displays
  ];
}
