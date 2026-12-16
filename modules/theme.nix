# Dark theme in any accent colour (heap-theme) and the Settings app (heap-settings)
{ config, pkgs, lib, ... }:
let
  pyapp = import ../lib/pyapp.nix { inherit pkgs; };
  appId = "org.heapos.Settings";

  # the default wallpaper in the machine's accent colour, dark and light
  wallpapers = pkgs.runCommand "heap-wallpapers" { } ''
    ${pkgs.python3}/bin/python3 ${../apps/theme/wallpaper.py} \
      --out $out/share/backgrounds/heap --accent ${lib.escapeShellArg config.heap.accent}
  '';

  theme = pyapp {
    name = "heap-theme";
    src = ../apps/theme;
    extraInputs = [ pkgs.gsettings-desktop-schemas (lib.getLib pkgs.dconf) ]; # for `gsettings` to save
    runtimeDeps = [ pkgs.glib pkgs.swaybg ];
    wrapperArgs = [
      "--set" "HEAP_WALLPAPER_DIR" "${wallpapers}/share/backgrounds/heap"
      "--set" "HEAP_DOCK_DEFAULT_STYLE" "${pkgs.nwg-dock-hyprland}/share/nwg-dock-hyprland/style.css"
    ];
  };

  settingsItem = pkgs.makeDesktopItem {
    name = appId; # same as the window's app id, so the dock shows the right icon
    desktopName = "Settings";
    comment = "Change how HeapOS looks and works";
    exec = "heap-settings";
    icon = appId;
    startupWMClass = appId;
    categories = [ "Settings" ];
    keywords = [ "theme" "color" "wallpaper" "wifi" "bluetooth" "sound" "display" "keyboard" "timezone" "update" ];
  };

  settings = (pyapp {
    name = "heap-settings";
    src = ../apps/settings;
    runtimeDeps = [ theme pkgs.pulseaudio ]; # pactl, for the sound page
    wrapperArgs = [ "--set" "HEAP_XKB_RULES" "${pkgs.xkeyboard-config}/share/X11/xkb/rules/evdev.lst" ];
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
