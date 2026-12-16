{ pkgs, ... }:
let
  chromium = pkgs.chromium.override { enableWideVine = true; }; # DRM, needed for Apple Music
  # the window class Chromium gives an --app window
  webClass = url: "chrome-${builtins.head (builtins.match "https://([^/]+).*" url)}__-Default";
  webIcons = pkgs.runCommand "heap-web-icons" { } ''
    mkdir -p $out/share/icons/hicolor/scalable/apps
    cp ${../apps/webicons}/*.svg $out/share/icons/hicolor/scalable/apps/
  '';
  webApp = name: title: url: pkgs.makeDesktopItem {
    inherit name;
    desktopName = title;
    exec = "${chromium}/bin/chromium --app=${url}";
    icon = "heap-${name}";
    startupWMClass = webClass url;
    categories = [ "Network" ];
  };
in {
  programs.firefox = { enable = true; package = pkgs.firefox-devedition; };
  xdg.mime.defaultApplications = {
    "text/html" = "firefox-devedition.desktop";
    "x-scheme-handler/http" = "firefox-devedition.desktop";
    "x-scheme-handler/https" = "firefox-devedition.desktop";
    "application/pdf" = "org.gnome.Papers.desktop";
  };
  environment.systemPackages = with pkgs; [
    chromium
    webIcons
    (webApp "whatsapp" "WhatsApp" "https://web.whatsapp.com")
    (webApp "chatgpt" "ChatGPT" "https://chatgpt.com")
    (webApp "gemini" "Gemini" "https://gemini.google.com")
    (webApp "claude" "Claude" "https://claude.ai")
    (webApp "apple-music" "Apple Music" "https://music.apple.com")
    (webApp "instagram" "Instagram" "https://www.instagram.com")
    discord vscode libreoffice
    # open-source stand-ins for the Apple apps
    iotas               # Notes
    foliate             # Books
    errands             # Reminders
    gnome-calendar gnome-contacts geary
    loupe shotwell      # Preview (images), Photos
    papers              # Preview (PDF)
    gnome-calculator gnome-clocks gnome-maps gnome-weather
    gnome-sound-recorder snapshot rnote
    nautilus file-roller gnome-text-editor ptyxis
  ];
}
