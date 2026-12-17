#!/bin/bash
# Puts HeapOS's own files into a system: install-files.sh ROOT ("/" for this computer). Used while
# the image is built and again by `heap update`, so it must be safe to run any number of times.
set -euo pipefail
src=$(cd "$(dirname "$0")/.." && pwd)
root=${1:?usage: install-files.sh ROOT}
root=${root%/}
share=$root/usr/share/heapos

# ---- the apps ----
rm -rf "$share/apps" "$share/wallpapers" "$share/source"
mkdir -p "$share/apps" "$share/wallpapers" "$root/usr/bin" "$root/usr/share/applications" \
  "$root/usr/share/icons/hicolor/scalable/apps"
cp -r "$src"/apps/{dock,installer,launcher,settings,store,theme,welcome} "$share/apps/"
cp "$src"/assets/wallpapers/* "$share/wallpapers/"
find "$share" -name __pycache__ -type d -prune -exec rm -rf {} +
echo fedora > "$share/edition"
# what the installer reads its own settings from
mkdir -p "$share/installer" && cp "$src/installer/authorized_keys" "$share/installer/"

app() { # command folder [environment...]
  local name=$1 folder=$2
  shift 2
  { echo '#!/bin/sh'
    for assignment in "$@"; do echo "export $assignment"; done
    echo "exec /usr/bin/python3 /usr/share/heapos/apps/$folder/main.py \"\$@\""
  } > "$root/usr/bin/$name"
  chmod 755 "$root/usr/bin/$name"
}
shell_library=/usr/lib64/libgtk4-layer-shell.so.0
app heap-dock dock "HEAP_LAYER_SHELL=$shell_library"
app heap-launcher-daemon launcher "HEAP_LAYER_SHELL_LIB=$shell_library"
app heap-store store
app heap-theme theme HEAP_WALLPAPER_DIR=/usr/share/heapos/wallpapers
app heap-settings settings HEAP_WALLPAPER_DIR=/usr/share/heapos/wallpapers HEAP_XKB_RULES=/usr/share/X11/xkb/rules/evdev.lst
app heap-welcome welcome
app heap-installer installer

entry() { # id name comment exec icon categories [extra line]
  printf '[Desktop Entry]\nType=Application\nName=%s\nComment=%s\nExec=%s\nIcon=%s\nCategories=%s;\n%s\n' \
    "$2" "$3" "$4" "$5" "$6" "${7:-}" > "$root/usr/share/applications/$1.desktop"
}
entry org.heapos.Store store "Install, remove and update apps" heap-store heap-store "System;PackageManager" StartupWMClass=org.heapos.Store
entry org.heapos.Settings settings "Change how HeapOS looks and works" heap-settings org.heapos.Settings Settings StartupWMClass=org.heapos.Settings
entry org.heapos.Welcome "welcome" "Set up HeapOS and learn your way around" heap-welcome heap-welcome System StartupWMClass=org.heapos.Welcome
entry org.heapos.Installer installer "Put HeapOS on this computer" heap-installer heap-installer System StartupWMClass=org.heapos.Installer
web() { # name title url
  local host=${3#https://}
  host=${host%%/*}
  entry "$1" "$2" "$2" "/usr/bin/google-chrome-stable --app=$3" "heap-$1" Network "StartupWMClass=chrome-${host}__-Default"
}
web whatsapp whatsapp https://web.whatsapp.com
web chatgpt chatgpt https://chatgpt.com
web gemini gemini https://gemini.google.com
web claude claude https://claude.ai
web apple-music "apple music" https://music.apple.com
web instagram instagram https://www.instagram.com

icons=$root/usr/share/icons/hicolor/scalable/apps
cp "$src"/apps/webicons/*.svg "$icons/"
cp "$src/apps/settings/icon.svg" "$icons/org.heapos.Settings.svg"
cp "$src/apps/store/data/heap-store.svg" "$icons/heap-store.svg"
cp "$src/apps/welcome/icon.svg" "$icons/heap-welcome.svg"
cp "$src/installer/icon.svg" "$icons/heap-installer.svg"

# the HeapOS icon theme: WhiteSur, with the right pictures for names it does not know
theme=$root/usr/share/icons/HeapOS
rm -rf "$theme" && mkdir -p "$theme/apps"
printf '%s\n' '[Icon Theme]' 'Name=HeapOS' 'Inherits=WhiteSur-dark,WhiteSur,Adwaita,hicolor' \
  'Directories=apps' '[apps]' 'Size=128' 'MinSize=16' 'MaxSize=512' 'Type=Scalable' 'Context=Applications' > "$theme/index.theme"
alias_icon() {
  local name=$1 other found
  shift
  for other in "$@"; do
    found=$(find -L "$root"/usr/share/icons/WhiteSur* -path '*apps*' -name "$other.svg" -print -quit 2>/dev/null || true)
    if [ -n "$found" ]; then cp -L "$found" "$theme/apps/$name.svg"; return 0; fi
  done
}
alias_icon heap-whatsapp whatsapp
alias_icon heap-apple-music apple-music itunes multimedia-audio-player
alias_icon heap-instagram instagram
alias_icon heap-chatgpt chatgpt
alias_icon heap-claude claude
alias_icon heap-gemini gemini
alias_icon heap-store org.gnome.Software softwarecenter
alias_icon org.heapos.Settings preferences-system org.gnome.Settings
alias_icon firefox-devedition firefox-developer-edition firefox-nightly firefox
alias_icon org.gnome.Ptyxis org.gnome.Terminal utilities-terminal
alias_icon code visual-studio-code com.visualstudio.code vscode
alias_icon org.gnome.World.Iotas notes org.gnome.Notes
alias_icon com.github.johnfactotum.Foliate books org.gnome.Books

# ---- commands, services and settings ----
cp -r --no-preserve=ownership "$src/fedora/files/." "$root/"
install -m755 "$src/fedora/scripts/helper.sh" "$root/usr/bin/heap-helper"
install -m755 "$src/fedora/scripts/heap.sh" "$root/usr/bin/heap"
install -m755 "$src/scripts/firstboot-server.sh" "$root/usr/bin/heap-setup"
# the installer: the shared engine with the Fedora way of installing put in before it starts
{ sed '/^main "\$@"$/d' "$src/scripts/install.sh"; cat "$src/fedora/scripts/install-system.sh"; echo 'main "$@"'; } \
  > "$root/usr/bin/heap-install"
sed -i '1i #!/bin/bash' "$root/usr/bin/heap-install"
chmod 755 "$root/usr/bin/heap-install"

for conf in hyprland.lua hypridle.conf hyprlock.conf; do
  install -Dm644 "$src/desktop/$conf" "$root/etc/xdg/hypr/$conf"
done
[ -f "$root/etc/heap-keyboard" ] || echo us > "$root/etc/heap-keyboard"
mkdir -p "$root/etc/heap/local"
[ -f "$root/etc/heap/packages.json" ] || echo '[]' > "$root/etc/heap/packages.json"

# short lower-case names, the same in the bar, the app grid and search
local_apps=$root/usr/local/share/applications
mkdir -p "$local_apps"
rm -f "$local_apps"/*.desktop
python3 "$share/apps/dock/names.py" "$root/usr/share/applications" "$local_apps"
find "$share" -name __pycache__ -type d -prune -exec rm -rf {} +
# things that would only clutter the app grid
for id in vim gvim uuctl hp-uiscan hplip nm-connection-editor nwg-displays blueman-manager org.pulseaudio.pavucontrol \
          org.freedesktop.Xwayland nwg-drawer htop btop; do
  file=$local_apps/$id.desktop
  [ -f "$file" ] || { [ -f "$root/usr/share/applications/$id.desktop" ] || continue
                      cp "$root/usr/share/applications/$id.desktop" "$file"; }
  sed -i -e '/^NoDisplay=/d' -e 's/^\[Desktop Entry\]$/&\nNoDisplay=true/' "$file"
done

if [ -z "$root" ]; then
  command -v dconf >/dev/null && dconf update
  gtk-update-icon-cache -qf /usr/share/icons/HeapOS 2>/dev/null || true
  update-desktop-database -q /usr/local/share/applications 2>/dev/null || true
  systemctl --global enable heap-launcher.service heap-wallpaper.timer >/dev/null 2>&1 || true
fi
