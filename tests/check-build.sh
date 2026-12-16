#!/bin/sh
# Run on the build machine: does what was built hold everything that was asked for?
#   check-build.sh <installed desktop toplevel> <live ISO file>
sys=${1:?usage: check-build.sh toplevel iso}
iso=${2:?usage: check-build.sh toplevel iso}
bad=0
ok() { printf 'ok       %s\n' "$1"; }
no() { printf 'MISSING  %s\n' "$1"; bad=$((bad + 1)); }
app() { if ls "$sys/sw/share/applications/$1.desktop" >/dev/null 2>&1; then ok "$2"; else no "$2 ($1.desktop)"; fi; }
bin() { if [ -x "$sys/sw/bin/$1" ]; then ok "$2"; else no "$2 ($1)"; fi; }

app firefox-devedition "Firefox Developer Edition"
app whatsapp "WhatsApp"
app discord "Discord"
app chatgpt "ChatGPT"
app gemini "Gemini"
app claude "Claude"
app apple-music "Apple Music"
app instagram "Instagram"
app startcenter "LibreOffice"
app code "VS Code"
app org.gnome.gitlab.cheywood.Iotas "Notes (Iotas)"
app com.github.johnfactotum.Foliate "Books (Foliate)"
app io.github.mrvladus.List "Reminders (Errands)"
app org.gnome.Calendar "Calendar"
app org.gnome.Contacts "Contacts"
app org.gnome.Geary "Mail (Geary)"
app org.gnome.Papers "PDF viewer"
app org.gnome.Loupe "Image viewer"
app org.gnome.Shotwell "Photos"
app org.gnome.Nautilus "Files"
app org.gnome.Ptyxis "Terminal"
app com.softhoarders.cache.store "CACHE Store"
app com.softhoarders.cache.Settings "Settings"
app com.softhoarders.CacheWelcome "First-boot guide"
bin claude "Claude Code"
bin opencode "OpenCode"
bin Hyprland "Hyprland"
bin cache-launcher "Search (Super+Space)"
bin cache "cache command"
bin ydotool "Agent control of mouse and keyboard"
for t in cache-update.timer; do
  if [ -e "$sys/etc/systemd/system/$t" ] || [ -e "$sys/etc/systemd/system/timers.target.wants/$t" ]; then ok "Automatic updates"; else no "Automatic updates ($t)"; fi
done
if [ -e "$sys/etc/systemd/system/broadcom-wl.service" ]; then ok "Wi-Fi driver service for this Mac"; else no "broadcom-wl.service"; fi
kernel=$(basename "$(readlink -f "$sys/kernel-modules/lib/modules/"*)")
if find -L "$sys/kernel-modules/lib/modules" -name 'wl.ko*' | grep -q .; then ok "Broadcom wl module for kernel $kernel"; else no "wl.ko for $kernel"; fi
if [ -e "$sys/sw/bin/pkexec" ] && grep -q pkexec "$sys/activate" "$sys"/etc/systemd/system/suid-sgid-wrappers.service 2>/dev/null; then ok "Password prompt helper (pkexec)"
else
  start=$(sed -n 's/^ExecStart=//p' "$sys/etc/systemd/system/suid-sgid-wrappers.service")
  if grep -q pkexec "$start" 2>/dev/null; then ok "Password prompt helper (pkexec)"; else no "setuid pkexec wrapper"; fi
fi

printf 'ISO      %s bytes\n' "$(stat -c %s "$iso")"
printf '%s missing\n' "$bad"
[ "$bad" = 0 ]
