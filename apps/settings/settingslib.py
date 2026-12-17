"""The parts of Settings that need no display: page names, reading command output, plain words."""
import json
import os
import re
import tempfile

# name (for --page), title, icon
PAGES = (
    ("appearance", "Appearance", "preferences-desktop-appearance-symbolic"),
    ("dock", "Dock & Control Center", "view-app-grid-symbolic"),
    ("displays", "Displays", "video-display-symbolic"),
    ("network", "Network", "network-wireless-symbolic"),
    ("bluetooth", "Bluetooth", "bluetooth-symbolic"),
    ("sound", "Sound", "audio-volume-high-symbolic"),
    ("keyboard", "Keyboard", "input-keyboard-symbolic"),
    ("timezone", "Time zone", "preferences-system-time-symbolic"),
    ("drivers", "Drivers", "application-x-addon-symbolic"),
    ("updates", "Updates", "system-software-install-symbolic"),
    ("about", "About", "help-about-symbolic"),
)

_ALIASES = {
    "theme": "appearance", "wallpaper": "appearance", "colors": "appearance", "colours": "appearance",
    "display": "displays", "screens": "displays", "monitors": "displays",
    "wifi": "network", "wi-fi": "network",
    "audio": "sound", "volume": "sound",
    "time": "timezone", "time-zone": "timezone", "clock": "timezone",
    "bar": "dock", "topbar": "dock", "top-bar": "dock", "control-center": "dock",
    "driver": "drivers", "firmware": "drivers",
    "update": "updates", "upgrade": "updates",
    "info": "about",
}

# blue first, as on macOS
ACCENTS = (
    ("Blue", "#0a84ff"), ("Purple", "#bf5af2"), ("Pink", "#ff375f"), ("Red", "#ff453a"),
    ("Orange", "#ff9f0a"), ("Yellow", "#ffd60a"), ("Green", "#32d74b"), ("Graphite", "#8e8e93"),
)

# the dock's options: (key, default). The dock reads the same file (apps/dock/docklib.py)
DOCK_DEFAULTS = {"clock24": False, "date": True, "seconds": False, "player": True, "search": True,
                 "battery_percent": True}


def dock_path(env):
    home = env.get("HOME") or os.path.expanduser("~")
    return os.path.join(env.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "heap", "dock.json")


def read_dock(path):
    """The whole file as a dict; empty when missing or broken."""
    try:
        with open(path, encoding="utf-8") as handle:
            saved = json.load(handle)
    except (OSError, ValueError):
        return {}
    return saved if isinstance(saved, dict) else {}


def dock_value(saved, key):
    return saved[key] if isinstance(saved.get(key), bool) else DOCK_DEFAULTS[key]


def write_dock(path, key, value):
    """Set one option (None forgets it) and keep the rest; the file is replaced whole."""
    saved = read_dock(path)
    if value is None:
        saved.pop(key, None)
    else:
        saved[key] = value
    os.makedirs(os.path.dirname(path), exist_ok=True)
    handle, temporary = tempfile.mkstemp(dir=os.path.dirname(path), suffix=".tmp")
    with os.fdopen(handle, "w", encoding="utf-8") as output:
        json.dump(saved, output, indent=2)
    os.replace(temporary, path)


def clock_format(twenty_four):
    """The lock screen's clock, as a `date` format."""
    return "%H:%M" if twenty_four else "%-I:%M %p"


# what heap-helper accepts for "set"
_HELPER_VALUE = re.compile(r"^[A-Za-z0-9_+,/-]+$")
_ANSI = re.compile(r"\x1b\[[0-9;?]*[ -/]*[@-~]")


def text_on(color):
    """Black or white text for a '#rrggbb' background, whichever reads better (same as heap-theme)."""
    channels = [int(color[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = (v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in channels)
    luminance = 0.2126 * r + 0.7152 * g + 0.0722 * b
    dark = 0.0065  # luminance of #101312
    return "#ffffff" if 1.05 / (luminance + 0.05) >= (luminance + 0.05) / (dark + 0.05) else "#101312"


def resolve_page(name):
    """The page id for a --page value, or None if there is no such page."""
    if not name:
        return None
    key = str(name).strip().lower()
    key = _ALIASES.get(key, key)
    return key if key in [page[0] for page in PAGES] else None


def clean_line(line):
    """One line of command output without colour codes or progress-bar rewrites."""
    return _ANSI.sub("", line).rstrip("\r\n").split("\r")[-1].rstrip()


# ---------------------------------------------------------------- network

def split_terse(line):
    """Split a line of `nmcli -t` output; colons inside values are written as \\:."""
    fields, current, escaped = [], [], False
    for char in line:
        if escaped:
            current.append(char)
            escaped = False
        elif char == "\\":
            escaped = True
        elif char == ":":
            fields.append("".join(current))
            current = []
        else:
            current.append(char)
    fields.append("".join(current))
    return fields


def parse_wifi(text):
    """From `nmcli -t -f IN-USE,SSID,SIGNAL,SECURITY device wifi list`, one entry per name."""
    networks = {}
    for line in text.splitlines():
        fields = split_terse(line)
        if len(fields) != 4 or not fields[1]:
            continue
        in_use, ssid, signal, security = fields
        entry = {"ssid": ssid, "active": in_use.strip() == "*",
                 "signal": int(signal) if signal.isdigit() else 0,
                 "security": "" if security in ("--", "") else security}
        old = networks.get(ssid)
        if old is None or (entry["active"], entry["signal"]) > (old["active"], old["signal"]):
            networks[ssid] = entry
    return sorted(networks.values(), key=lambda n: (not n["active"], -n["signal"], n["ssid"].lower()))


def saved_wifi(text):
    """Names from `nmcli -t -f NAME,TYPE connection show` that are Wi-Fi."""
    names = set()
    for line in text.splitlines():
        fields = split_terse(line)
        if len(fields) == 2 and fields[1] == "802-11-wireless":
            names.add(fields[0])
    return names


def connection_summary(text):
    """A sentence from `nmcli -t -f TYPE,STATE,CONNECTION device status`."""
    found = []
    for line in text.splitlines():
        fields = split_terse(line)
        if len(fields) == 3 and fields[1].startswith("connected") and fields[0] in ("wifi", "ethernet"):
            kind = "Wi-Fi" if fields[0] == "wifi" else "Cable"
            found.append("%s: %s" % (kind, fields[2]))
    return "Connected. " + ", ".join(found) if found else "Not connected"


def signal_words(signal):
    if signal >= 70:
        return "Strong signal"
    if signal >= 40:
        return "Fair signal"
    return "Weak signal"


# ---------------------------------------------------------------- bluetooth and sound

def parse_bluetooth(text):
    """From `bluetoothctl show`."""
    match = re.search(r"^\s*Powered:\s*(yes|no)\s*$", text, re.M)
    return {"present": match is not None, "powered": bool(match and match.group(1) == "yes")}


def parse_audio_devices(text):
    """From `pactl -f json list sinks` or `... sources`; monitor sources are left out."""
    try:
        data = json.loads(text)
    except ValueError:
        return []
    devices = []
    for item in data if isinstance(data, list) else []:
        name = item.get("name")
        if not name or name.endswith(".monitor"):
            continue
        percents = []
        for channel in (item.get("volume") or {}).values():
            match = re.match(r"\s*(\d+)%", str(channel.get("value_percent", "")))
            if match:
                percents.append(int(match.group(1)))
        devices.append({"name": name, "description": item.get("description") or name,
                        "volume": max(percents) if percents else 0, "mute": bool(item.get("mute"))})
    return devices


# ---------------------------------------------------------------- keyboard and time

def parse_layouts(text):
    """[(code, name)] from xkeyboard-config's rules/evdev.lst."""
    layouts, inside = [], False
    for line in text.splitlines():
        if line.startswith("!"):
            inside = line.split()[1:] == ["layout"]
            continue
        parts = line.split(None, 1)
        if inside and len(parts) == 2 and parts[0] != "custom" and _HELPER_VALUE.match(parts[0]):
            layouts.append((parts[0], parts[1].strip()))
    return sorted(layouts, key=lambda item: item[1].lower())


def parse_timezones(text):
    """Zone names from `timedatectl list-timezones` or zone1970.tab."""
    zones = set()
    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        fields = line.split("\t")
        name = fields[2] if len(fields) >= 3 else fields[0].strip()
        if _HELPER_VALUE.match(name):
            zones.add(name)
    zones.add("UTC")
    return sorted(zones)


def timezone_from_link(target):
    """'/etc/zoneinfo/Europe/Bucharest' -> 'Europe/Bucharest'."""
    marker = "zoneinfo/"
    at = target.rfind(marker)
    return target[at + len(marker):] if at != -1 else None


# ---------------------------------------------------------------- updates

def automatic_updates(path):
    """The autoUpdate key of machine.json; missing means on. None if the file cannot be read."""
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
    except FileNotFoundError:
        return True
    except (OSError, ValueError):
        return None
    return bool(data.get("autoUpdate", True)) if isinstance(data, dict) else None


def last_update(path, now_text):
    """A sentence about the last automatic update, or None if there has been none.

    now_text turns a timestamp into words. The file is written by heap-update.service.
    """
    try:
        with open(path, encoding="utf-8") as handle:
            data = json.load(handle)
        result, when = data["result"], data.get("time") or data["last_attempt"]
        words = {"updated": "Updates were installed", "current": "Everything was up to date",
                 "partial": "Updates were installed, but something did not restart cleanly",
                 "failed": "It did not work, and nothing was changed",
                 "running": "Running now", "interrupted": "It was interrupted"}[result]
        sentence = "%s (%s)" % (words, now_text(when))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    if data.get("restart_needed") and result != "failed":
        sentence += ". Restart the computer to finish"
    return sentence


def snapshot_versions(database="/usr/lib/sysimage/rpm/rpmdb.sqlite", snapshots="/var/lib/heap-snapshots"):
    """Fedora: {'current': None, 'installed': time of the last package change, 'previous': snapshot or None}."""
    try:
        installed = os.stat(database).st_mtime
    except OSError:
        return None
    try:
        earlier = sorted(os.listdir(snapshots))
    except OSError:
        earlier = []
    return {"current": None, "installed": installed, "previous": earlier[-1] if earlier else None}


def system_versions(profiles="/nix/var/nix/profiles"):
    """What is installed: {'current': number, 'installed': time, 'previous': number or None}."""
    if profiles == "/nix/var/nix/profiles" and os.path.exists("/usr/share/heapos/edition"):
        return snapshot_versions()
    try:
        current = re.match(r"system-(\d+)-link$", os.path.basename(os.readlink(os.path.join(profiles, "system"))))
        numbers = [int(m.group(1)) for m in
                   (re.match(r"system-(\d+)-link$", n) for n in os.listdir(profiles)) if m]
        if not current:
            return None
        number = int(current.group(1))
        installed = os.lstat(os.path.join(profiles, "system-%d-link" % number)).st_mtime
    except OSError:
        return None
    older = [n for n in numbers if n < number]
    return {"current": number, "installed": installed, "previous": max(older) if older else None}


def helper_failure(status, output):
    """What to tell the user when heap-helper did not succeed: (heading, sentence)."""
    if status == 126:
        return "Nothing changed", "The password window was closed."
    if status == 127:
        if "not found" in output.lower() or "no such file" in output.lower():
            return "Nothing changed", "The HeapOS system helper is missing from this computer."
        return "Nothing changed", "The password was not accepted."
    lines = [clean_line(line).strip() for line in output.splitlines()]
    lines = [line for line in lines if line]
    errors = [line for line in lines if line.lower().startswith("error:") and len(line) > len("error:")]
    detail = errors[-1][len("error:"):].strip() if errors else (lines[-1] if lines else "")
    sentence = "The change could not be applied."
    if detail:
        sentence += " The system said: %s" % detail[:300]
    return "That did not work", sentence


# ---------------------------------------------------------------- about

def parse_os_release(text):
    values = {}
    for line in text.splitlines():
        key, sep, value = line.partition("=")
        if sep and not key.startswith("#"):
            values[key.strip()] = value.strip().strip('"')
    return values


def processor_name(cpuinfo):
    match = re.search(r"^model name\s*:\s*(.+)$", cpuinfo, re.M)
    return " ".join(match.group(1).split()) if match else None


def memory_bytes(meminfo):
    match = re.search(r"^MemTotal:\s*(\d+)\s*kB", meminfo, re.M)
    return int(match.group(1)) * 1024 if match else None


def size_words(count):
    value = float(count)
    for unit in ("bytes", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            return ("%.0f %s" if unit in ("bytes", "KB", "MB") or value >= 100 else "%.1f %s") % (value, unit)
        value /= 1024


# ---------------------------------------------------------------- drivers

def driver_catalog(path):
    """[(group name, [driver, ...])] from drivers.json, in the file's order."""
    with open(path, encoding="utf-8") as handle:
        drivers = json.load(handle)["drivers"]
    if os.path.exists("/usr/share/heapos/edition"):  # Fedora: only those that have a package there
        drivers = [driver for driver in drivers if driver.get("fedora")]
    groups = {}
    for driver in drivers:
        groups.setdefault(driver["group"], []).append(driver)
    return list(groups.items())


def driver_choices(path):
    """What machine.json says about drivers, or None if it cannot be read."""
    try:
        with open(path, encoding="utf-8") as handle:
            machine = json.load(handle)
        return {"nonfree": bool(machine.get("nonfree", True)), "nvidia": bool(machine.get("nvidia", False)),
                "drivers": sorted(str(name) for name in machine.get("drivers", []))}
    except (OSError, ValueError, AttributeError, TypeError):
        return None


_DEVICE_KINDS = (("Network", "Network controller"), ("Wired network", "Ethernet controller"),
                 ("Graphics", "VGA compatible controller"), ("Graphics", "3D controller"),
                 ("Sound", "Audio device"), ("Camera", "Multimedia controller"))


def hardware_drivers(lspci_output):
    """`lspci -k` -> [(kind, device name, driver in use or None)] for the parts people ask about."""
    found, device = [], None
    for line in lspci_output.splitlines():
        if line and not line[0].isspace():
            device = None
            for kind, words in _DEVICE_KINDS:
                mark = " %s: " % words
                if mark in line:
                    device = [kind, line.split(mark, 1)[1].split(" (rev ")[0], None]
                    found.append(device)
                    break
        elif device and line.strip().startswith("Kernel driver in use:"):
            device[2] = line.split(":", 1)[1].strip()
    return [tuple(item) for item in found]
