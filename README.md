# CACHE (NixOS edition)

Personal OS setup. `david-server` = desktop plus services, `cache-server` = no GUI.

Status: first draft, evaluated only. Not installed or booted anywhere.

Not ported yet: CD spinner and music watchers, subtitle grabber and media watch,
watched-file cleanup, OpenDisplay receiver, morning paper, AnyDesk,
lid/fan/power-button scripts.

## Reinstall from nothing
1. Build the USB image on any x86_64 Linux machine with Nix:
   `nix build .#nixosConfigurations.installer.config.system.build.isoImage`
2. Write `result/iso/*.iso` to a USB stick, boot it (hold Option on a Mac), plug in Ethernet.
3. `sudo cache-install david-server`, `cache-desktop` or `cache-server`  (erases the disk)

Works on 64-bit Intel/AMD machines that boot with UEFI. Secure Boot must be off.
NVIDIA cards use the open `nouveau` driver unless you set `cache.nvidia = true;`.
4. From your Mac: `scripts/restore.sh david@HOST`

The config rebuilds the system. Your files do not: they come from a backup.
