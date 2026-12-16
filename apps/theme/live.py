"""Making a running desktop pick up the new theme, and putting the wallpaper up.

No gi imports. Everything that touches other programs goes through a Desktop object so tests
can replace it.
"""
import hashlib
import os
import shlex
import shutil
import signal
import subprocess
import time

import themelib
import wallpaper

INTERFACE = "org.gnome.desktop.interface"


# ---------------------------------------------------------------- processes

def program_name(argv0):
    """'/nix/store/x/bin/.waybar-wrapped' -> 'waybar'."""
    name = os.path.basename(argv0)
    if name.startswith(".") and name.endswith("-wrapped"):
        name = name[1:-len("-wrapped")]
    return name


def find_processes(name, proc_root="/proc", uid=None):
    """[(pid, argv)] of this user's processes running the program called name."""
    uid = os.getuid() if uid is None else uid
    found = []
    try:
        entries = os.listdir(proc_root)
    except OSError:
        return found
    for entry in entries:
        if not entry.isdigit():
            continue
        folder = os.path.join(proc_root, entry)
        try:
            if os.stat(folder).st_uid != uid:
                continue
            with open(os.path.join(folder, "cmdline"), "rb") as handle:
                raw = handle.read()
        except OSError:
            continue
        argv = [part.decode("utf-8", "surrogateescape") for part in raw.split(b"\0")]
        if argv and argv[-1] == "":
            argv.pop()
        if argv and program_name(argv[0]) == name:
            found.append((int(entry), argv))
    return sorted(found)


def lua_string(text):
    return '"%s"' % text.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


# ---------------------------------------------------------------- the desktop

class Desktop:
    def __init__(self, env=None):
        self.env = os.environ if env is None else env

    @property
    def wayland(self):
        return bool(self.env.get("WAYLAND_DISPLAY"))

    @property
    def hyprland(self):
        return bool(self.env.get("HYPRLAND_INSTANCE_SIGNATURE"))

    @property
    def session_bus(self):
        runtime = self.env.get("XDG_RUNTIME_DIR")
        return bool(self.env.get("DBUS_SESSION_BUS_ADDRESS")
                    or (runtime and os.path.exists(os.path.join(runtime, "bus"))))

    def run(self, argv, timeout=15):
        """(exit status, output). Never raises."""
        try:
            done = subprocess.run(argv, capture_output=True, text=True, errors="replace", timeout=timeout)
        except FileNotFoundError:
            return 127, "%s is not installed" % argv[0]
        except (OSError, subprocess.TimeoutExpired) as error:
            return 1, str(error)
        return done.returncode, (done.stdout + done.stderr).strip()

    def spawn(self, argv):
        """Start a long-running desktop program that outlives us."""
        if self.hyprland:
            # through the compositor, so it gets the session's environment and not ours
            line = " ".join(shlex.quote(a) for a in ["uwsm", "app", "--"] + argv)
            status, output = self.run(["hyprctl", "dispatch", "hl.dsp.exec_cmd(%s)" % lua_string(line)])
            if status == 0 and output == "ok":
                return True
        if not shutil.which(argv[0]):
            return False
        subprocess.Popen(argv, start_new_session=True, stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return True

    def processes(self, name):
        return find_processes(name)

    def stop(self, pids, wait=3.0):
        for pid in pids:
            try:
                os.kill(pid, signal.SIGTERM)
            except OSError:
                pass
        deadline = time.monotonic() + wait
        while time.monotonic() < deadline:
            if not any(os.path.exists("/proc/%d" % pid) for pid in pids):
                return
            time.sleep(0.05)

    def send(self, pids, signum):
        for pid in pids:
            try:
                os.kill(pid, signum)
            except OSError:
                pass

    def sleep(self, seconds):
        time.sleep(seconds)


# ---------------------------------------------------------------- reloading

def apply_gsettings(theme, desktop):
    """Dark or light, the GTK3 theme and the closest named accent. Returns warnings."""
    if not desktop.session_bus:
        return []
    dark = theme["mode"] == "dark"
    wanted = (
        ("color-scheme", "prefer-dark" if dark else "prefer-light", True),
        ("gtk-theme", "adw-gtk3-dark" if dark else "adw-gtk3", True),
        ("accent-color", themelib.nearest_named_accent(theme["accent"]), False),
    )
    warnings = []
    for key, value, required in wanted:
        status, current = desktop.run(["gsettings", "get", INTERFACE, key])
        if status == 0 and current.strip("'") == value:
            continue
        status, output = desktop.run(["gsettings", "set", INTERFACE, key, value])
        if status != 0 and required:
            warnings.append("Apps were not told about the new look: %s" % (output or "gsettings failed"))
            break
    return warnings


def reload_surfaces(theme, changed, desktop):
    """Tell running programs about changed files. Returns warnings."""
    warnings = []
    if not desktop.wayland:
        return warnings
    if "hyprland" in changed and desktop.hyprland:
        status, output = desktop.run(["hyprctl", "reload"])
        if status != 0:
            warnings.append("Window borders will change after you log in again: %s" % output)
    if "waybar" in changed:
        desktop.send([pid for pid, _ in desktop.processes("waybar")], signal.SIGUSR2)
    if "mako" in changed and desktop.processes("mako"):
        desktop.run(["makoctl", "reload"])
    if "dock" in changed:
        running = desktop.processes("nwg-dock-hyprland")
        if running:
            # the dock only reads its style when it starts
            argv = running[0][1]
            desktop.stop([pid for pid, _ in running])
            if not desktop.spawn(["nwg-dock-hyprland"] + argv[1:]):
                warnings.append("The dock could not be started again")
    return warnings


# ---------------------------------------------------------------- wallpaper

def default_wallpaper(theme, cache_home, shipped_dir=None, draw=wallpaper.write):
    """Path of the HeapOS wallpaper for this accent and mode, drawing it if necessary."""
    name = wallpaper.file_name(theme["accent"], theme["mode"])
    if shipped_dir:
        shipped = os.path.join(shipped_dir, name)
        if os.path.isfile(shipped):
            return shipped
    folder = os.path.join(cache_home, "heap", "wallpapers")
    path = os.path.join(folder, name)
    if not os.path.isfile(path):
        draw(path, theme["accent"], theme["mode"])
        # keep only the handful used most recently
        others = sorted((os.path.join(folder, n) for n in os.listdir(folder) if n.endswith(".png")),
                        key=os.path.getmtime, reverse=True)
        for old in others[6:]:
            if old != path:
                os.unlink(old)
    return path


def resolve_wallpaper(theme, cache_home, shipped_dir=None, draw=wallpaper.write):
    """(swaybg arguments, warnings) for the chosen wallpaper."""
    choice = theme["wallpaper"]
    background = themelib.PALETTES[theme["mode"]]["bg"]
    warnings = []
    if choice == "none":
        return ["-c", background], warnings
    if choice and choice.startswith("#"):
        return ["-c", choice], warnings
    if choice:
        if os.path.isfile(choice):
            return ["-i", choice, "-m", "fill"], warnings
        warnings.append("The picture %s is gone, showing the HeapOS wallpaper instead" % choice)
    try:
        return ["-i", default_wallpaper(theme, cache_home, shipped_dir, draw), "-m", "fill"], warnings
    except OSError as error:
        warnings.append("Could not draw the wallpaper: %s" % (error.strerror or error))
        return ["-c", background], warnings


def show_wallpaper(args, desktop):
    """Run exactly one swaybg showing args. Calling it again changes nothing."""
    if not desktop.wayland:
        return []
    running = desktop.processes("swaybg")
    if len(running) == 1 and running[0][1][1:] == args:
        return []
    if not desktop.spawn(["swaybg"] + args):
        return ["The wallpaper could not be shown: swaybg is not installed"]
    if running:
        desktop.sleep(0.6)  # let the new one draw first, so the screen does not flash
        desktop.stop([pid for pid, _ in running])
    return []


def keep_picture(path, config_home):
    """Copy a chosen picture next to the settings, so moving or deleting the original is harmless."""
    with open(path, "rb") as handle:
        data = handle.read()
    if not (data.startswith(b"\x89PNG\r\n\x1a\n") or data.startswith(b"\xff\xd8\xff")):
        raise themelib.ThemeError("%s is not a PNG or JPEG picture" % os.path.basename(path))
    folder = os.path.join(config_home, "heap")
    suffix = ".png" if data.startswith(b"\x89PNG") else ".jpg"
    kept = os.path.join(folder, "wallpaper-%s%s" % (hashlib.sha1(data).hexdigest()[:12], suffix))
    os.makedirs(folder, exist_ok=True)
    if not os.path.isfile(kept):
        with open(kept + ".part", "wb") as handle:
            handle.write(data)
        os.replace(kept + ".part", kept)
    for name in os.listdir(folder):
        other = os.path.join(folder, name)
        if name.startswith("wallpaper-") and name.endswith((".png", ".jpg")) and other != kept:
            os.unlink(other)
    return kept
