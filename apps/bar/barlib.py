"""The top bar's pinned apps: which they are, their icons, and focus-or-start. No gi imports."""
import json
import os
from urllib.parse import urlsplit

MARK = "// Managed by heap-bar. Delete this line to keep your own bar."
PINNED = ["org.gnome.Nautilus", "firefox-devedition", "org.gnome.Ptyxis", "org.heapos.Store",
          "org.heapos.Settings", "claude", "chatgpt", "gemini", "code", "whatsapp", "discord",
          "instagram", "apple-music", "startcenter", "org.gnome.World.Iotas", "org.gnome.Geary",
          "org.gnome.Calendar"]


def data_dirs(env):
    home = env.get("HOME") or os.path.expanduser("~")
    user = env.get("XDG_DATA_HOME") or os.path.join(home, ".local/share")
    system = env.get("XDG_DATA_DIRS") or "/run/current-system/sw/share"
    return [user] + [d for d in system.split(":") if d]


def user_file(env):
    home = env.get("HOME") or os.path.expanduser("~")
    return os.path.join(env.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "heap", "pinned.json")


def pinned(env):
    try:
        with open(user_file(env), encoding="utf-8") as handle:
            names = json.load(handle)
        if isinstance(names, list):
            return [n for n in names if isinstance(n, str)]
    except (OSError, ValueError):
        pass
    return list(PINNED)


def save_pinned(env, names):
    path = user_file(env)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8") as handle:
        json.dump(names, handle, indent=2)
    os.replace(path + ".part", path)


def entry(env, app_id):
    """The [Desktop Entry] keys of an installed app, or None."""
    for folder in data_dirs(env):
        try:
            with open(os.path.join(folder, "applications", app_id + ".desktop"), encoding="utf-8") as handle:
                lines = handle.read().splitlines()
        except OSError:
            continue
        values, inside = {}, False
        for line in lines:
            if line.startswith("["):
                inside = line.strip() == "[Desktop Entry]"
            elif inside and "=" in line:
                key, value = line.split("=", 1)
                values[key.strip()] = value.strip()
        return values
    return None


def icon_path(env, name):
    if os.path.isabs(name):
        return name if os.path.isfile(name) else None
    sizes = ("scalable", "128x128", "256x256", "96x96", "64x64", "48x48", "512x512")
    for theme in ("hicolor", "Adwaita"):
        for size in sizes:
            for folder in data_dirs(env):
                for ext in (".svg", ".png"):
                    path = os.path.join(folder, "icons", theme, size, "apps", name + ext)
                    if os.path.isfile(path):
                        return path
    for folder in data_dirs(env):
        for ext in (".svg", ".png"):
            path = os.path.join(folder, "pixmaps", name + ext)
            if os.path.isfile(path):
                return path
    return None


def window_classes(app_id, values):
    """The window classes (lower case) this app's windows may have."""
    names = {app_id.lower()}
    if values.get("StartupWMClass"):
        names.add(values["StartupWMClass"].lower())
    for word in values.get("Exec", "").split():
        if word.startswith("--app="):
            names.add("chrome-%s__-default" % urlsplit(word[6:]).hostname)
    return names


def find_window(clients, classes):
    """The address of this app's most recently used window, or None."""
    mine = [c for c in clients if str(c.get("class", "")).lower() in classes]
    if not mine:
        return None
    return min(mine, key=lambda c: c.get("focusHistoryID", 1 << 30)).get("address")


def config(env):
    """(waybar settings, names of pins that are not installed)."""
    modules, left, ignored, missing = {}, ["custom/apps"], [], []
    for number, app_id in enumerate(pinned(env)):
        values = entry(env, app_id)
        path = icon_path(env, values.get("Icon", "")) if values else None
        if not path:
            missing.append(app_id)
            continue
        name = "image#pin%d" % number
        left.append(name)
        modules[name] = {"path": path, "size": 20, "tooltip": False, "on-click": "heap-bar open " + app_id}
        ignored += [values.get("StartupWMClass") or app_id, app_id]
        for found in window_classes(app_id, values):
            if found.startswith("chrome-"):
                ignored.append(found.replace("-default", "-Default"))
    settings = {
        "layer": "top", "position": "top", "height": 32,
        "modules-left": left + ["wlr/taskbar"],
        "modules-center": ["clock"],
        "modules-right": ["tray", "bluetooth", "network", "pulseaudio", "battery", "custom/power"],
        "custom/apps": {"format": "\U000f003b", "on-click": "heap-apps", "tooltip": False},
        "wlr/taskbar": {"format": "{icon}", "icon-size": 20, "on-click": "activate",
                        "on-click-middle": "close", "ignore-list": sorted(set(ignored))},
        "clock": {"format": "{:%a %d %b  %H:%M}", "tooltip-format": "<tt>{calendar}</tt>"},
        "bluetooth": {"format": "\U000f00af", "format-connected": "\U000f00b1", "format-disabled": "\U000f00b2",
                      "format-off": "\U000f00b2", "on-click": "blueman-manager"},
        "network": {"format-wifi": "\U000f05a9", "format-ethernet": "\U000f0200", "format-disconnected": "\U000f05aa",
                    "tooltip-format": "{essid}{ifname}", "on-click": "nm-connection-editor"},
        "pulseaudio": {"format": "\U000f057e {volume}%", "format-muted": "\U000f075f", "on-click": "pavucontrol"},
        "battery": {"format": "{capacity}% \U000f0079", "format-charging": "{capacity}% \U000f0084"},
        "custom/power": {"format": "⏻", "on-click": "heap-power", "tooltip": False},
    }
    settings.update(modules)
    return settings, missing
