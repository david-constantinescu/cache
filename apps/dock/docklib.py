"""Everything the dock decides without drawing anything: apps, windows, status. No gi imports."""
import glob
import json
import os
import re
from urllib.parse import urlsplit

PINNED = ["org.gnome.Nautilus", "firefox-devedition", "org.gnome.Ptyxis", "org.heapos.Store",
          "org.heapos.Settings", "claude", "chatgpt", "gemini", "code", "whatsapp", "discord",
          "instagram", "apple-music", "startcenter", "org.gnome.World.Iotas", "org.gnome.Geary",
          "org.gnome.Calendar"]

# windows that belong to the desktop itself, not to an app the user runs
NOT_APPS = {"polkit-gnome-authentication-agent-1", "gcr-prompter", "nm-applet", "nm-openconnect-auth-dialog"}
SAFE_ID = re.compile(r"^[A-Za-z0-9._+-]+$")


# ---------------------------------------------------------------- installed apps

def data_dirs(env):
    home = env.get("HOME") or os.path.expanduser("~")
    user = env.get("XDG_DATA_HOME") or os.path.join(home, ".local/share")
    system = env.get("XDG_DATA_DIRS") or "/run/current-system/sw/share"
    return [user] + [d for d in system.split(":") if d]


def read_entry(path):
    """The [Desktop Entry] keys of a .desktop file, or None."""
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            lines = handle.read().splitlines()
    except OSError:
        return None
    values, inside = {}, False
    for line in lines:
        if line.startswith("["):
            inside = line.strip() == "[Desktop Entry]"
        elif inside and "=" in line:
            key, value = line.split("=", 1)
            values[key.strip()] = value.strip()
    return values


def window_classes(app_id, values):
    """The window classes (lower case) this app's windows may have."""
    names = {app_id.lower()}
    if values.get("StartupWMClass"):
        names.add(values["StartupWMClass"].lower())
    for word in values.get("Exec", "").split():
        if word.startswith("--app="):
            names.add("chrome-%s__-default" % urlsplit(word[6:]).hostname)
    return names


class Apps:
    """The installed apps, and which app a window belongs to."""

    def __init__(self, env):
        self.entries = {}
        for folder in data_dirs(env):
            for path in sorted(glob.glob(os.path.join(glob.escape(folder), "applications", "*.desktop"))):
                app_id = os.path.basename(path)[:-len(".desktop")]
                if app_id not in self.entries:
                    values = read_entry(path)
                    if values is not None:
                        self.entries[app_id] = values
        self.classes = {}
        # apps that show in menus win over hidden helpers that claim the same windows
        for app_id, values in sorted(self.entries.items(), key=lambda kv: kv[1].get("NoDisplay") == "true"):
            for name in window_classes(app_id, values):
                self.classes.setdefault(name, app_id)
        for app_id in self.entries:  # "org.gnome.Nautilus" also answers to "nautilus"
            self.classes.setdefault(app_id.rsplit(".", 1)[-1].lower(), app_id)

    def installed(self, app_id):
        return app_id in self.entries

    def name(self, app_id):
        return self.entries.get(app_id, {}).get("Name") or app_id

    def icon(self, app_id):
        return self.entries.get(app_id, {}).get("Icon") or app_id

    def for_class(self, window_class):
        lower = window_class.lower()
        return self.classes.get(lower) or self.classes.get(lower.rsplit(".", 1)[-1]) or window_class


# ---------------------------------------------------------------- pinned apps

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


def pin(env, app_id, keep):
    names = [n for n in pinned(env) if n != app_id]
    if keep:
        names.append(app_id)
    save_pinned(env, names)


# ---------------------------------------------------------------- windows

def recency(window):
    """0 is the window used last."""
    value = window.get("focusHistoryID", -1)
    return value if value >= 0 else 1 << 30


def group_windows(clients, apps):
    """{app id: its windows, most recently used first}."""
    groups = {}
    for window in clients:
        name = str(window.get("class") or window.get("initialClass") or "")
        if not name or name in NOT_APPS or window.get("mapped") is False:
            continue
        groups.setdefault(apps.for_class(name), []).append(window)
    for windows in groups.values():
        windows.sort(key=recency)
    return groups


def dock_items(pins, apps, groups, seen):
    """App ids for the dock: the pinned ones, then whatever else is running, in the order it first appeared.

    seen is a list kept by the caller between calls.
    """
    seen[:] = [a for a in seen if a in groups]
    seen.extend(sorted(a for a in groups if a not in seen))
    shown = [a for a in pins if apps.installed(a)]
    return shown + [a for a in seen if a not in shown]


def dots(windows):
    return min(len(windows), 4)


def focused_app(groups):
    for app_id, windows in groups.items():
        if windows and windows[0].get("focusHistoryID") == 0:
            return app_id
    return None


def switch_order(groups):
    """Apps for the switcher, the one in use first, then by when each was last used."""
    return sorted(groups, key=lambda a: recency(groups[a][0]))


def step(index, delta, count):
    return (index + delta) % count if count else 0


def raise_order(windows):
    """Addresses to focus one after another so the app's newest window ends on top with focus."""
    return [w["address"] for w in sorted(windows, key=recency, reverse=True)]


def next_window(windows):
    """Cycling through one app's windows: the one that has waited longest."""
    return max(windows, key=recency)["address"] if len(windows) > 1 else None


# ---------------------------------------------------------------- text

def clock_time(microseconds):
    total = max(0, int(microseconds // 1_000_000))
    hours, rest = divmod(total, 3600)
    minutes, seconds = divmod(rest, 60)
    return "%d:%02d:%02d" % (hours, minutes, seconds) if hours else "%d:%02d" % (minutes, seconds)


def marquee_offset(elapsed, text_width, area_width, gap=40, speed=30, pause=2.0):
    """How far a title too long for its space has scrolled, after elapsed seconds."""
    if text_width <= area_width:
        return 0
    distance = text_width + gap
    lap = pause + distance / speed
    moving = elapsed % lap - pause
    return 0 if moving <= 0 else moving * speed


# ---------------------------------------------------------------- status

def split_terse(line):
    """One line of `nmcli -t`, where ':' separates and '\\:' is a colon."""
    return [part.replace("\\:", ":").replace("\\\\", "\\") for part in re.split(r"(?<!\\):", line)]


def parse_wifi(output):
    """`nmcli -t -f IN-USE,SIGNAL,SECURITY,SSID device wifi list` as one row per network, strongest first."""
    best = {}
    for line in output.splitlines():
        parts = split_terse(line)
        if len(parts) < 4 or not parts[3]:
            continue
        used, signal, security, ssid = parts[0] == "*", int(parts[1] or 0), parts[2], parts[3]
        old = best.get(ssid)
        if old is None or (used, signal) > (old["active"], old["signal"]):
            best[ssid] = {"ssid": ssid, "signal": signal, "secure": security not in ("", "--"), "active": used}
    return sorted(best.values(), key=lambda n: (not n["active"], -n["signal"], n["ssid"].lower()))


def parse_devices(output):
    """`nmcli -t -f TYPE,STATE,CONNECTION device` -> (kind of the connection in use, its name)."""
    found = {}
    for line in output.splitlines():
        parts = split_terse(line)
        if len(parts) >= 3 and parts[1].startswith("connected") and "externally" not in parts[1]:
            found.setdefault(parts[0], parts[2])
    for kind in ("ethernet", "wifi", "gsm", "bt"):
        if kind in found:
            return kind, found[kind]
    return None, ""


def signal_level(signal):
    for limit, name in ((75, "excellent"), (50, "good"), (25, "ok")):
        if signal >= limit:
            return name
    return "weak"


def parse_volume(output):
    """`wpctl get-volume` -> (0.0..1.5, muted), or None."""
    match = re.search(r"Volume:\s*([0-9.]+)(\s*\[MUTED\])?", output)
    return (float(match.group(1)), bool(match.group(2))) if match else None


def volume_icon(volume, muted):
    if muted or volume <= 0:
        name = "muted"
    else:
        name = "high" if volume > 0.66 else "medium" if volume > 0.33 else "low"
    return "audio-volume-%s-symbolic" % name


def _number(path):
    try:
        with open(path, encoding="ascii") as handle:
            return int(handle.read().strip())
    except (OSError, ValueError):
        return None


def _word(path):
    try:
        with open(path, encoding="ascii") as handle:
            return handle.read().strip()
    except OSError:
        return ""


def battery(root="/sys/class/power_supply"):
    """{"percent", "charging", "full", "seconds"} of the computer's battery, or None."""
    for folder in sorted(glob.glob(os.path.join(root, "*"))):
        if _word(os.path.join(folder, "type")) != "Battery" or _word(os.path.join(folder, "scope")) == "Device":
            continue  # a mouse's or a phone's battery is not this computer's
        percent = _number(os.path.join(folder, "capacity"))
        if percent is None:
            continue
        status = _word(os.path.join(folder, "status"))
        seconds = None
        for now, full, rate in (("charge_now", "charge_full", "current_now"),
                                ("energy_now", "energy_full", "power_now")):
            have, top, flow = (_number(os.path.join(folder, name)) for name in (now, full, rate))
            if have is not None and top is not None and flow:
                left = top - have if status == "Charging" else have
                seconds = int(max(0, left) * 3600 / abs(flow))
                break
        return {"percent": max(0, min(100, percent)), "charging": status == "Charging",
                "full": status == "Full", "seconds": seconds}
    return None


def battery_text(state):
    if state["full"]:
        return "Fully charged"
    text = "Charging" if state["charging"] else "On battery"
    if state["seconds"]:
        hours, minutes = divmod(state["seconds"] // 60, 60)
        left = "%d h %02d min" % (hours, minutes) if hours else "%d min" % minutes
        text += ", %s %s" % (left, "until full" if state["charging"] else "left")
    return text


def light(root, pattern):
    """(device name, share from 0 to 1) of the first light under root matching pattern, or None."""
    for folder in sorted(glob.glob(os.path.join(root, pattern))):
        now = _number(os.path.join(folder, "brightness"))
        top = _number(os.path.join(folder, "max_brightness"))
        if now is not None and top:
            return os.path.basename(folder), now / top
    return None
