# HeapOS Lite (plan)

A HeapOS for very old computers: the same look and ideas (one bar at the top, search that takes a sentence,
Control Center, the Store, `heap` commands), on a base that fits in a few hundred megabytes of memory.

## Choices

| Part | Choice | Why |
| --- | --- | --- |
| Base | Alpine Linux (x86 and x86-64 images) | Smallest real distribution: about 130 MB installed, OpenRC instead of systemd, and an i686 build for pre-2008 machines. |
| Compositor | labwc (wlroots) | Hyprland needs a GPU with OpenGL ES 2; labwc also runs on software rendering (pixman). Floating windows, like the full edition. |
| Toolkit | the same GTK 4 apps, drawn with the cairo renderer (`GSK_RENDERER=cairo`) | Reuses the dock, Settings, Store, launcher and Control Center unchanged. |
| Swap | zram plus a small swap file | Keeps 1 GB machines usable. |
| Defaults | blur, shadows and animations off | These are the settings that cost the most on weak graphics. |

Floor: 1 GB of memory and a 2008-or-later processor is the honest minimum for the GTK 4 apps. Below that, only the
text-mode server edition makes sense; a GTK 3 port of the bar is the way to go lower.

## What has to change in the code

1. `apps/dock/hypr.py` talks to Hyprland (`hyprctl`, its socket). The dock needs a window-list backend
   for labwc: the wlr-foreign-toplevel protocol, through a small helper, with the same interface.
2. `desktop/hyprland.lua` becomes `lite/labwc/rc.xml`, `autostart` and `menu.xml`: same shortcuts
   (Super+Space, Super+Q, Alt+Tab, Super+T/E/S/comma, Fn row through keyd).
3. systemd units (`heap-dock.service`, `heap-polkit.service`, update timer) become OpenRC services.
4. `heap` commands: `heap install` uses `apk`; Flatpak is optional because it costs memory.
5. Build: an Alpine `mkimage` profile built in a privileged container, then booted in QEMU with `-m 1024`
   and with 512 to measure what fails.

## Status

Not started beyond this plan. Nothing here has been built or booted.
