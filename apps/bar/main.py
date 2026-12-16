"""heap-bar: the top bar.

    heap-bar start            write the bar's settings and run it
    heap-bar open APP         focus the app's window, or start it
    heap-bar pin|unpin APP    change the pinned apps (APP is a desktop entry name)
"""
import json
import os
import subprocess
import sys

import barlib


def write_config(env):
    home = env.get("HOME") or os.path.expanduser("~")
    folder = os.path.join(env.get("XDG_CONFIG_HOME") or os.path.join(home, ".config"), "waybar")
    path = os.path.join(folder, "config.jsonc")
    try:
        with open(path, encoding="utf-8") as handle:
            if not handle.readline().startswith("// Managed by heap-bar"):
                return  # the user's own bar
    except FileNotFoundError:
        pass
    settings, missing = barlib.config(env)
    for name in missing:
        print("heap-bar: %s is not installed, so it is not in the bar" % name, file=sys.stderr)
    os.makedirs(folder, exist_ok=True)
    with open(path + ".part", "w", encoding="utf-8") as handle:
        handle.write(barlib.MARK + "\n" + json.dumps(settings, indent=2, ensure_ascii=False) + "\n")
    os.replace(path + ".part", path)


def open_app(env, app_id):
    values = barlib.entry(env, app_id)
    if values is None:
        print("heap-bar: no app called %s" % app_id, file=sys.stderr)
        return 1
    listing = subprocess.run(["hyprctl", "clients", "-j"], capture_output=True, text=True)
    try:
        clients = json.loads(listing.stdout)
    except ValueError:
        clients = []
    address = barlib.find_window(clients, barlib.window_classes(app_id, values))
    if address:
        for call in ('hl.dsp.focus({ window = "address:%s" })', 'hl.dsp.window.bring_to_top()'):
            subprocess.run(["hyprctl", "dispatch", call % address if "%s" in call else call],
                           stdout=subprocess.DEVNULL)
        return 0
    os.execvp("uwsm", ["uwsm", "app", "--", app_id + ".desktop"])


def main(argv, env=os.environ):
    command, rest = (argv[0], argv[1:]) if argv else ("help", [])
    if command == "start" and not rest:
        write_config(env)
        os.execvp("waybar", ["waybar"])
    if command == "open" and len(rest) == 1:
        return open_app(env, rest[0])
    if command in ("pin", "unpin") and len(rest) == 1:
        names = [n for n in barlib.pinned(env) if n != rest[0]]
        if command == "pin":
            names.append(rest[0])
        barlib.save_pinned(env, names)
        write_config(env)
        subprocess.run(["pkill", "-SIGUSR2", "-x", "waybar|.waybar-wrapped"])
        return 0
    print(__doc__, file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
