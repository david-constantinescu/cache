"""Reading what is on this machine. No GTK here."""
import datetime
import json
import os


class Paths:
    def __init__(self, **overrides):
        home = os.path.expanduser("~")
        self.packages = "/etc/cache/packages.json"
        self.flake_lock = "/etc/cache/flake.lock"
        self.machine = "/etc/cache/local/machine.json"
        self.manifest = "/etc/xdg/cache/store.json"
        self.apps_dir = "/run/current-system/sw/share/applications"
        self.theme_user = os.path.join(home, ".config/cache/theme.json")
        self.theme_default = "/etc/xdg/cache/theme.json"
        self.appstream = "/var/lib/flatpak/appstream/flathub/x86_64/active"
        for key, value in overrides.items():
            if not hasattr(self, key):
                raise AttributeError(key)
            setattr(self, key, value)


def read_json(path, default):
    """(value, problem). A missing file is not a problem."""
    try:
        with open(path, encoding="utf-8") as handle:
            value = json.load(handle)
    except FileNotFoundError:
        return default, None
    except (OSError, ValueError) as error:
        return default, "Couldn't read %s: %s" % (path, error)
    if not isinstance(value, type(default)):
        return default, "%s doesn't contain what CACHE expects." % path
    return value, None


def read_added(paths):
    """nixpkgs attributes the user added, and a problem message if unreadable."""
    value, problem = read_json(paths.packages, [])
    return [item for item in value if isinstance(item, str)], problem


def read_manifest(paths):
    """Written by modules/store.nix: package folders of included and added apps."""
    value, _ = read_json(paths.manifest, {})
    return {"included": dict(value.get("included") or {}),
            "added": dict(value.get("added") or {})}


def theme_mode(paths):
    for path in (paths.theme_user, paths.theme_default):
        value, _ = read_json(path, {})
        if value.get("mode") in ("dark", "light"):
            return value["mode"]
    return "dark"


def auto_update(paths):
    value, _ = read_json(paths.machine, {})
    return value.get("autoUpdate", True) is not False


def versions_date(paths):
    """The date of the nixpkgs revision the system is built from, or None."""
    lock, _ = read_json(paths.flake_lock, {})
    try:
        stamp = lock["nodes"]["nixpkgs"]["locked"]["lastModified"]
        return datetime.date.fromtimestamp(stamp)
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        return None


class Entry:
    """A .desktop file."""

    def __init__(self, id, name, icon, path, comment="", hidden=False):
        self.id = id
        self.name = name
        self.icon = icon
        self.path = path
        self.comment = comment
        self.hidden = hidden


def parse_desktop(path, desktop="Hyprland"):
    values, inside = {}, False
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            for line in handle:
                line = line.strip()
                if line.startswith("["):
                    inside = line == "[Desktop Entry]"
                elif inside and "=" in line and not line.startswith("#"):
                    key, value = line.split("=", 1)
                    values[key.strip()] = value.strip()
    except OSError:
        return None
    if values.get("Type", "Application") != "Application" or not values.get("Name"):
        return None
    only = [item for item in values.get("OnlyShowIn", "").split(";") if item]
    never = [item for item in values.get("NotShowIn", "").split(";") if item]
    hidden = (values.get("NoDisplay") == "true" or values.get("Hidden") == "true"
              or values.get("Terminal") == "true"
              or bool(only and desktop not in only) or desktop in never)
    return Entry(os.path.basename(path), values["Name"], values.get("Icon"), path,
                 values.get("Comment", ""), hidden)


def desktop_entries(directory):
    """The entries a person would see in a launcher, sorted by name."""
    try:
        names = sorted(os.listdir(directory))
    except OSError:
        return []
    entries = (parse_desktop(os.path.join(directory, name))
               for name in names if name.endswith(".desktop"))
    return sorted((e for e in entries if e and not e.hidden), key=lambda e: e.name.lower())


def package_entries(folder):
    return desktop_entries(os.path.join(folder, "share/applications")) if folder else []


def best_entry(entries, hints):
    """The desktop entry to open for a package that may ship several."""
    hints = [hint.lower() for hint in hints if hint]
    for hint in hints:
        for entry in entries:
            if entry.id.lower() == hint + ".desktop":
                return entry
    for hint in hints:
        for entry in entries:
            if hint in entry.id.lower():
                return entry
    return entries[0] if entries else None
