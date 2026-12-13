# Contracts between CACHE's parts

## Ownership (only touch your own files)
| Part | Files |
|---|---|
| installer | installer/, apps/installer/, scripts/install.sh, tests/installer* |
| store | apps/store/, modules/store.nix, tests/store* |
| launcher | apps/launcher/, modules/launcher.nix, tests/launcher* |
| theme + settings | apps/theme/, apps/settings/, modules/theme.nix, tests/theme* |
| welcome + updates | apps/welcome/, modules/welcome.nix, modules/updates.nix, modules/server-welcome.nix, scripts/firstboot-server.sh, tests/welcome* |

Everything else (flake.nix, lib/, modules/{base,options,cli,desktop,server,...}.nix,
scripts/{helper,cache}.sh, desktop/) is shared. Do not edit it; report needed changes instead.

## Apps
Python 3 + GTK4 + libadwaita, built with `lib/pyapp.nix` (`(import ../lib/pyapp.nix { inherit pkgs; }) { name, src, ... }`),
entry point `main.py`. Keep logic that needs no display in separate modules with no `gi` import,
so unit tests run anywhere with `python3 -m unittest`. No KDE libraries, ever.

## Commands
- `cache-launcher`  toggles the search overlay (Super+Space)
- `cache-store`     software store (Super+S)
- `cache-settings`  settings, including theme colours (Super+,)
- `cache-welcome [--if-first-run]`  first-boot guide
- `cache-theme apply [--startup]` | `set accent #RRGGBB` | `set mode dark|light` | `set wallpaper PATH|none` | `get`
- `cache-power`, `cache-screenshot`, `cache-clipboard`  (in desktop.nix)
- `cache-helper` (root, via `pkexec cache-helper ...` from GUIs): `install NAME`, `remove NAME`, `update`,
  `rebuild`, `rollback`, `set autoUpdate|autoLogin|nvidia true|false`, `set timeZone|keyboard VALUE`.
  It takes the lock /run/lock/cache.lock, prints progress lines, exit 0 = applied. NAME is a nixpkgs attribute path.

## Files
- System flake: /etc/cache (root-owned git repo). Active config name: /etc/cache/local/config-name
  (`david-server`, `cache-desktop`, `cache-server`). Always `nixos-rebuild --flake /etc/cache#<that name>`,
  never the hostname.
- /etc/cache/packages.json: JSON array of nixpkgs attribute paths added by the user.
- /etc/cache/local/machine.json keys: user, fullName, hostName, disk, encrypt, timeZone, locale, keyboard,
  autoLogin, autoUpdate, nvidia, accent. local/hardware.nix: `nixos-generate-config --no-filesystems` output.
- Theme: ~/.config/cache/theme.json {accent, mode, wallpaper}; system default /etc/xdg/cache/theme.json.
  cache-theme renders: ~/.config/gtk-3.0/gtk.css, gtk-4.0/gtk.css, waybar/style.css (imports
  /etc/xdg/waybar/style.css then redefines colours), ~/.config/cache/hypr-colors.lua
  (`return { accent = "rgba(rrggbbff)", background = "#rrggbb" }`), fuzzel/fuzzel.ini, mako/config.
- First-run marker: ~/.config/cache/welcome-done
- Hyprland is 0.57 with a Lua config (desktop/hyprland.lua).

## Pinned software
nixpkgs branch nixos-26.11 (see flake.lock). Verify option and package names against it, never from memory.

## Hard rules for builders
- Never run anything that partitions, formats, installs or reboots, on any machine.
- Do not ssh to 192.168.100.10 except for light read-only lookups (reading files in /nix/store, `ls`).
  No `nix eval`/`nix build` there: integration does that serially.
- Don't commit, push or publish anything.
