# HeapOS

A personal Linux system built on NixOS, with its own desktop (on Hyprland), installer, store,
search, settings and automatic updates. The ISO is a live desktop with the installer on it.

Parked for later: a server edition without a GUI (`heap-server` still in the flake, not offered by
the installer) and a Fedora-based version.

## Drivers and getting online

- The stick carries every driver HeapOS has, including the Broadcom Wi-Fi one that most Macs need.
  "Extra drivers and firmware" (in the installer, later in Settings, Drivers) turns the non-free ones
  off or on. Settings, Drivers also adds more: USB Wi-Fi adapters, printers, scanners, controllers,
  tablets, fingerprint readers, and shows which driver each part of the computer is using.
- With no Wi-Fi, plug in a phone by USB, also during installation: USB tethering on Android, or
  Personal Hotspot on an iPhone (unlock it and tap Trust).

## The desktop

- The dock, a bar on top: the HeapOS menu and the names of the open apps (a dot for every window) on the
  left, what is playing (with its controls) in the very middle, and the Control Center and the
  date and time on the right. Only what is open is in the bar; start things with Super, Super+Space or the
  menu. Right-click a name for its windows, New Window and Quit.
- The Control Center has Wi-Fi, Bluetooth, Airplane Mode, Do Not Disturb, Night Shift, brightness,
  keyboard light, sound and microphone, battery and Low Power Mode, screenshot, screen recording (without
  sound), Keep Awake and more. It hangs from the top right corner to the screen's edge. Right-click it (or
  Settings, Dock & Control Center, Edit…) to add, remove, resize and rearrange controls. Super, Esc or a click
  elsewhere closes it.
- American formats by default: 6:41 PM, "December 17, 2026", letter paper, inches and °F, whatever the
  language. Settings, Dock & Control Center has 24-hour time and what the bar shows. The time zone is
  separate (Settings, Time zone).
  One desktop, no numbered workspaces, no title bars added to windows.
- Super on its own shows every app, and again closes it (it also closes the Control Center and open menus),
  Super+Space searches, Ctrl+W closes the window of a HeapOS app (Settings, Store, Welcome), Super+Q or Alt+F4 closes, Alt+Tab or Super+Tab
  switches apps as on a Mac (Alt+` cycles one app's windows),
  Super+F or Fn+F is full screen (Fn+F needs a keyboard whose Fn key the system can see, as Apple's).
- On Apple keyboards F1 to F12 are ordinary keys and Fn gives their special jobs. On other laptops
  that is the "Fn lock" option in the firmware setup.
- Trackpad scrolls as on a Mac, a mouse the usual way. Both can be changed in Settings, Keyboard.
- Dark, with a blue accent (change it in Settings, Appearance). The wallpaper is one of the national
  park photos, picked at random; Settings can change it every day, week or month, or use your own.
- Settings has pages for Appearance, Dock & Control Center, Windows (animations, gaps, corners, blur, shadows),
  Displays, Network, Bluetooth, Sound, Notifications, Energy (lock, display off and sleep timers), Mouse &
  Trackpad, Keyboard, Typing, Accessibility, Privacy & Security (remote login, disk encryption), Default Apps,
  Storage, Time zone, Drivers, Software Update and About (laid out as "About This Mac"). Choices are kept in
  `~/.config/heap/options.json`; the desktop reads what they write.
- Search (Super+Space) finds apps, settings (every single option), files and calculations. It also finds them by
  what they are for: "edit photos", "browse the internet", "bigger text". That is a small built-in word-meaning
  index over each app's description and keywords, not a neural model, so it costs almost no memory or time.

## Install

1. Write the ISO to a USB stick (balenaEtcher, or `dd`). Everything on the stick is erased.
2. Boot the computer from it (on a Mac, hold Option). UEFI only, Secure Boot off.
3. HeapOS starts from the stick with the installer open. "Try HeapOS first" lets you check Wi-Fi,
   sound and screen. The installer asks for language, network, drive and your account. It erases the whole
   drive you pick (no dual boot) and needs an internet connection.

A text installer is on Ctrl+Alt+F2: `heap-install`.

### Install and set up over SSH

The stick runs an SSH server and shows up as `heap-installer.local`. The public keys in `installer/authorized_keys`
(put yours there before building) log in as the live user (`live` on Fedora, `nixos` on NixOS) with no password:

    ssh live@heap-installer.local
    sudo heap-install          # asks for what is missing, or give every option: heap-install --help

No key on the stick? Press "Allow a password for that" on the installer's first page, or run `heap-remote on` on
the stick: it prints a one-time password. `heap-remote off` takes it away. Add `heap.remote=1` to the boot line to get
the password on the console of a computer with no screen to click on.

Remote access on the installed computer is chosen in the installer (Options) or with
`--ssh`, `--no-ssh`, `--ssh-key 'ssh-ed25519 ...'`, `--ssh-key-file FILE`, `--ssh-password-login`. A server has it on;
a desktop has it on if the stick carries keys. With keys, passwords stop working over SSH unless you allow them.
Afterwards, from any SSH session (Fedora edition): `heap ssh status`, `heap ssh add-key KEY|FILE|github:NAME`,
`heap ssh keys`, `heap ssh remove-key N`, `heap ssh password yes|no`, `heap ssh on|off`. The rest of `heap`
(`install`, `remove`, `update`, `set ...`) works the same way over SSH.

## Use

- Super+Space: search. Super+S: store. Super+,: settings. Super+T: terminal. Super+Q: close.
- The computer sleeps after 15 idle minutes or when the lid closes, and asks for your password on wake.

### The `heap` command

| Command | What it does |
|---|---|
| `heap install NAME...` / `heap remove NAME...` | add or remove apps (common names such as `firefox-dev`, `textedit`) |
| `heap search WORD` / `heap info NAME` / `heap list` | find apps in the catalog, nixpkgs or dnf, and Flathub |
| `heap update` | check for updates: brings the apps up to date (Flatpaks; on Fedora also the installed programs, but not the system) |
| `heap upgrade` | upgrade the whole system: HeapOS's own code, the system and its programs, Flatpaks, firmware |
| `heap rebuild` | apply `/etc/heap` as it is now, without updating anything |
| `heap rollback` | undo the last change (NixOS: previous generation; Fedora: the snapshot taken before it) |
| `heap set KEY VALUE` | `autoUpdate autoLogin nvidia nonfree ssh sshPassword sshKey timeZone keyboard drivers` |
| `heap connect git@github.com:OWNER/NAME.git` | let this computer fetch HeapOS's own code from a private repository |
| `heap ssh ...` (Fedora edition) | remote access, see above |

Every change is made by `heap-helper`, the only program that changes the system. It runs as root through
sudo or pkexec, takes one change at a time, and commits each applied change to the git history in `/etc/heap`.

## Updates

There are three kinds, so that checking is quick and upgrading is deliberate:

- **Check for updates** (`heap update`, Settings > Software Update > Check Now). Only apps: the Flatpaks, and on
  Fedora the installed programs except the system itself (kernel, systemd, graphics, desktop). On NixOS the
  programs come with the system, so this is Flatpaks only.
- **Upgrade** (`heap upgrade`, Settings > Software Update > Upgrade…) does all of this:
  1. If the computer is connected (see below), fetches HeapOS's own code: desktop, store, scripts and modules.
     Your choices in `/etc/heap/local/` and your package list are never replaced.
  2. Updates the system. NixOS: `nix flake update`, then a rebuild of `/etc/heap` and a switch. Fedora: a
     snapshot, then `dnf upgrade --refresh`.
  3. Updates the Flatpak apps (Flathub).
  4. Updates firmware through fwupd, when the hardware has any. Some firmware needs a restart to finish.
- **Security patches** (`heap-helper security`) are installed in the background, without asking, hourly when
  "Keep the system safe automatically" is on (the default). Fedora: `dnf upgrade --security`. NixOS: the system moves
  to the newest fixes of its release (nixpkgs follows the release branch, which gets fixes only), plus the
  Flatpaks. Neither fetches new HeapOS code or touches firmware, and neither runs while an update hold from
  a rollback is in place.

If step 1 or 2 of an upgrade fails, the current versions are kept. Steps 3 and 4 never fail it.

Without `heap connect`, an upgrade brings only packages, Flatpaks and firmware. To receive HeapOS's own changes too, run
`heap connect git@github.com:OWNER/NAME.git` once on the installed computer and add the key it prints to that repository
(Settings > Deploy keys, read-only). Whatever is pushed to `main` is then installed with administrator rights,
so guard the GitHub account. The configuration itself lives in `/etc/heap` on the computer, and rebuilds use that
folder, not GitHub.

## The Fedora edition

The same desktop and apps on Fedora 45, in `fedora/`. Build the ISO on a Linux computer with Docker
(about 100 GB free, 4 GB of memory plus swap, nothing runs privileged):

    ./fedora/build.sh

It differs from the NixOS edition in these ways:

- Installing copies the system on the stick to the drive, so it needs no internet.
- Updates are `dnf` and Flathub. When one changes something, a snapshot from just before it is kept and
  `heap rollback` returns there. That includes `/etc` (passwords, saved Wi-Fi), not your home folder.
- The web apps run in Google Chrome. Notes, Reminders and Rnote are fetched from Flathub at the first
  start with internet.
- Software Fedora does not ship comes from Mozilla, Google, Microsoft and Anthropic, from RPM Fusion
  (Wi-Fi driver, Discord), and from community repositories for Hyprland, keyd, the app grid and the
  volume popups (`fedora/repos/`). The login screen (regreet) and Mac fan control are built from source.

## Develop

Build the ISO on an x86_64 machine with Nix:

    nix build .#nixosConfigurations.installer.config.system.build.isoImage

Tests: `python3 -m unittest discover -s tests -p '*_test.py'`.

## What is in the repository

| Path | Contents |
|---|---|
| `apps/` | the HeapOS apps (Python and GTK): `dock` (top bar, control center, app switcher), `launcher` (search), `store`, `settings`, `welcome` (first-run), `installer`, `theme`, `webicons` |
| `desktop/` | Hyprland, hypridle and hyprlock configuration |
| `modules/` | the NixOS modules: base, desktop, drivers, extra firmware and drivers, NVIDIA, updates, SSH and server |
| `hosts/`, `installer/`, `flake.nix` | the system definition and the live installer stick for the NixOS edition |
| `scripts/` | `install.sh` (the install engine), `helper.sh` and `heap.sh`, `remote.sh` (`heap-remote`), `firstboot-server.sh` |
| `fedora/` | the Fedora edition: container build, package lists, extra repositories, its own helper and installer glue |
| `packages.json` | the apps installed through `heap install` |
| `docs/CONTRACTS.md` | the interfaces between the installer, the engine and the helper |
| `tests/` | unit tests, and `tests/vm/` for booting an ISO in a virtual machine |
| `assets/` | wallpapers, logos and icons |

## Two editions, one desktop

Both editions share `apps/` and `desktop/`. The installed computer says which one it is in
`/usr/share/heapos/edition` (Fedora only). The top bar shows the Nix or Fedora logo to match.

## The installer

Boot the stick, and the live desktop opens a graphical installer: Wi-Fi, keyboard, drive, account, colours, options
(drivers, encryption, remote access, desktop or server), then a summary. `sudo heap-install --help` shows the same
choices as flags, for scripted or SSH installs. Wi-Fi works on the stick for the 2012 MacBook Pro. Extra
non-free firmware can be added from the installer's Options.
