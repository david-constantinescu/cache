# CACHE

A personal Linux system built on NixOS, with its own desktop (on Hyprland), installer, store,
search, settings and automatic updates. The ISO is a live desktop with the installer on it.

Parked for later: a server edition without a GUI (`cache-server` still in the flake, not offered by
the installer) and a Fedora-based version.

## Install

1. Write the ISO to a USB stick (balenaEtcher, or `dd`). Everything on the stick is erased.
2. Boot the computer from it (on a Mac, hold Option). UEFI only, Secure Boot off.
3. CACHE starts from the stick with the installer open. "Try CACHE first" lets you check Wi-Fi,
   sound and screen. The installer asks for language, network, drive and your account. It erases the whole
   drive you pick (no dual boot) and needs an internet connection.

A text installer is on Ctrl+Alt+F2: `cache-install`.

## Use

- Super+Space: search. Super+S: store. Super+,: settings. Super+T: terminal. Super+Q: close.
- `cache install NAME`, `cache remove NAME`, `cache update`, `cache rollback`.

## Develop

Build the ISO on an x86_64 machine with Nix:

    nix build .#nixosConfigurations.installer.config.system.build.isoImage

Tests: `python3 -m unittest discover -s tests -p '*_test.py'`.
