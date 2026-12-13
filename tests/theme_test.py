"""Theme engine tests. Run: python3 -m unittest discover -s tests -p 'theme*.py'"""
import contextlib
import io
import json
import os
import signal
import struct
import sys
import tempfile
import unittest
import zlib

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "apps", "theme"))

import live  # noqa: E402
import main  # noqa: E402
import themelib  # noqa: E402
import wallpaper  # noqa: E402

DARK = {"accent": "#7ddb3b", "mode": "dark", "wallpaper": None}


class FakeDesktop(live.Desktop):
    def __init__(self, running=None, wayland=True):
        env = {"WAYLAND_DISPLAY": "wayland-1", "HYPRLAND_INSTANCE_SIGNATURE": "x",
               "DBUS_SESSION_BUS_ADDRESS": "unix:path=/x"} if wayland else {}
        super().__init__(env)
        self.running = dict(running or {})
        self.commands, self.spawned, self.stopped, self.signals, self.settings = [], [], [], [], {}
        self.next_pid = 100

    def run(self, argv, timeout=15):
        self.commands.append(argv)
        if argv[:2] == ["gsettings", "get"]:
            return 0, "'%s'" % self.settings.get(argv[3], "default")
        if argv[:2] == ["gsettings", "set"]:
            self.settings[argv[3]] = argv[4]
        return 0, "ok"

    def spawn(self, argv):
        self.spawned.append(argv)
        self.next_pid += 1
        self.running.setdefault(argv[0], []).append((self.next_pid, argv))
        return True

    def processes(self, name):
        return list(self.running.get(name, []))

    def stop(self, pids, wait=3.0):
        self.stopped += pids
        for name, entries in self.running.items():
            self.running[name] = [e for e in entries if e[0] not in pids]

    def send(self, pids, signum):
        self.signals += [(pid, signum) for pid in pids]

    def sleep(self, seconds):
        pass


class Base(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.home = temp.name
        self.config = os.path.join(self.home, ".config")
        self.cache = os.path.join(self.home, ".cache")

    def path(self, *parts):
        return os.path.join(self.config, *parts)

    def read(self, *parts):
        with open(self.path(*parts), encoding="utf-8") as handle:
            return handle.read()

    def put(self, text, *parts):
        os.makedirs(os.path.dirname(self.path(*parts)), exist_ok=True)
        with open(self.path(*parts), "w", encoding="utf-8") as handle:
            handle.write(text)

    def cli(self, *argv, desktop=None, extra=None):
        env = {"HOME": self.home, "CACHE_SYSTEM_THEME": os.path.join(self.home, "system.json")}
        env.update(extra or {})
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            status = main.main(list(argv), env=env, desktop=desktop or FakeDesktop(wayland=False))
        return status, out.getvalue(), err.getvalue()


class Values(unittest.TestCase):
    def test_colors(self):
        self.assertEqual(themelib.normalize_color("7DDB3B"), "#7ddb3b")
        for bad in ("#123", "green", "", "#12345g", "#1234567"):
            with self.assertRaises(themelib.ThemeError):
                themelib.normalize_color(bad)

    def test_wallpaper_values(self):
        self.assertIsNone(themelib.normalize_wallpaper("default"))
        self.assertIsNone(themelib.normalize_wallpaper(None))
        self.assertEqual(themelib.normalize_wallpaper("none"), "none")
        self.assertEqual(themelib.normalize_wallpaper("#AABBCC"), "#aabbcc")
        self.assertEqual(themelib.normalize_wallpaper("a.jpg", "/tmp/x"), "/tmp/x/a.jpg")
        with self.assertRaises(themelib.ThemeError):
            themelib.normalize_wallpaper("/tmp/a.webp")

    def test_text_is_readable(self):
        for accent in ("#7ddb3b", "#000000", "#ffffff", "#0000ff", "#f5c542", "#101312", "#808080"):
            self.assertGreaterEqual(themelib.contrast(themelib.on_color(accent), accent), 4.3, accent)
            for mode in ("dark", "light"):
                bg = themelib.PALETTES[mode]["bg"]
                self.assertGreaterEqual(themelib.contrast(themelib.readable(accent, bg), bg), 4.5,
                                        (accent, mode))

    def test_named_accent(self):
        self.assertEqual(themelib.nearest_named_accent("#7ddb3b"), "green")
        self.assertEqual(themelib.nearest_named_accent("#4c9aff"), "blue")
        self.assertEqual(themelib.nearest_named_accent("#ff5f57"), "red")
        self.assertEqual(themelib.nearest_named_accent("#8e9a93"), "slate")


class ImportBlock(unittest.TestCase):
    def test_new_file_and_twice(self):
        once = themelib.with_import_block(None)
        self.assertIn('@import url("cache-theme.css");', once)
        self.assertEqual(themelib.with_import_block(once), once)

    def test_user_content_is_kept_after_their_imports(self):
        user = '/* mine */\n@import url("a;b.css");\nwindow { color: red; }\n'
        result = themelib.with_import_block(user)
        self.assertLess(result.index('a;b.css'), result.index('cache-theme.css'))
        self.assertLess(result.index('cache-theme.css'), result.index('window {'))
        self.assertEqual(themelib.with_import_block(result), result)
        without = result.replace(themelib.BLOCK_BEGIN + '\n@import url("cache-theme.css");\n'
                                 + themelib.BLOCK_END + "\n", "")
        self.assertEqual(without, user)

    def test_import_without_newline(self):
        result = themelib.with_import_block('@import "x.css";')
        self.assertTrue(result.startswith('@import "x.css";\n' + themelib.BLOCK_BEGIN))


class Apply(Base):
    def test_first_run_then_nothing_changes(self):
        changed, notes, errors = themelib.write_all(DARK, self.config)
        self.assertEqual(errors, [])
        self.assertEqual(notes, [])
        self.assertEqual(changed, {"hyprland", "lock", "gtk3", "gtk4", "waybar", "fuzzel", "mako", "dock"})
        self.assertEqual(themelib.write_all(DARK, self.config)[0], set())
        self.assertIn('accent = "rgba(7ddb3bff)", background = "#101312"', self.read("cache", "hypr-colors.lua"))
        self.assertIn("--accent-bg-color: #7ddb3b", self.read("gtk-4.0", "cache-theme.css"))
        self.assertIn('file:///etc/xdg/waybar/style.css', self.read("waybar", "cache-theme.css"))
        self.assertIn("$accent = rgba(7ddb3bff)", self.read("cache", "hyprlock-colors.conf"))

    def test_own_files_are_never_replaced(self):
        for parts in (("fuzzel", "fuzzel.ini"), ("mako", "config"), ("nwg-dock-hyprland", "style.css")):
            self.put("mine\n", *parts)
        self.put("window { color: red; }\n", "gtk-4.0", "gtk.css")
        _, notes, errors = themelib.write_all(DARK, self.config)
        self.assertEqual(errors, [])
        self.assertEqual(len(notes), 3)
        self.assertEqual(self.read("fuzzel", "fuzzel.ini"), "mine\n")
        self.assertEqual(self.read("mako", "config"), "mine\n")
        self.assertTrue(self.read("gtk-4.0", "gtk.css").endswith("window { color: red; }\n"))

    def test_untouched_dock_default_is_replaced(self):
        default = os.path.join(self.home, "default.css")
        with open(default, "w") as handle:
            handle.write("window { background: blue; }\n")
        self.put("window { background: blue; }\n", "nwg-dock-hyprland", "style.css")
        themelib.write_all(DARK, self.config, default)
        self.assertIn(themelib.OWNER_MARK, self.read("nwg-dock-hyprland", "style.css"))

    def test_symlinked_user_css_stays_a_link(self):
        real = os.path.join(self.home, "dotfiles.css")
        with open(real, "w") as handle:
            handle.write("a { color: red; }\n")
        os.makedirs(self.path("gtk-3.0"))
        os.symlink(real, self.path("gtk-3.0", "gtk.css"))
        themelib.write_all(DARK, self.config)
        self.assertTrue(os.path.islink(self.path("gtk-3.0", "gtk.css")))
        with open(real) as handle:
            self.assertIn("cache-theme.css", handle.read())

    def test_display_layout_block(self):
        self.put("hl.monitor({})\n", "cache", "hyprland.lua")
        self.assertTrue(themelib.ensure_display_layout(self.config))
        self.assertFalse(themelib.ensure_display_layout(self.config))
        text = self.read("cache", "hyprland.lua")
        self.assertTrue(text.startswith(themelib.DISPLAYS_BEGIN))
        self.assertTrue(text.endswith("hl.monitor({})\n"))
        self.assertTrue(os.path.isdir(self.path("hypr")))
        self.assertFalse(os.path.exists(self.path("hypr", "hyprland.lua")))


class CommandLine(Base):
    def test_get_without_any_files(self):
        status, out, _ = self.cli("get")
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(out), DARK)

    def test_system_then_user(self):
        with open(os.path.join(self.home, "system.json"), "w") as handle:
            json.dump({"accent": "#112233", "mode": "dark", "wallpaper": None}, handle)
        self.assertEqual(self.cli("get", "accent")[1], "#112233\n")
        self.assertEqual(self.cli("set", "mode", "light")[0], 0)
        self.assertEqual(json.loads(self.cli("get")[1]), {"accent": "#112233", "mode": "light", "wallpaper": None})

    def test_set_accent(self):
        status, _, err = self.cli("set", "accent", "#FF0000")
        self.assertEqual(status, 0, err)
        self.assertEqual(json.loads(self.read("cache", "theme.json"))["accent"], "#ff0000")
        self.assertIn("#ff0000", self.read("mako", "config"))

    def test_bad_values_change_nothing(self):
        for argv in (("set", "accent", "red"), ("set", "mode", "blue"), ("set", "font", "x"), ("bogus",)):
            status, _, err = self.cli(*argv)
            self.assertEqual(status, 2, argv)
            self.assertTrue(err)
        self.assertFalse(os.path.exists(self.path("cache", "theme.json")))

    def test_broken_settings_file(self):
        self.put("{ nope", "cache", "theme.json")
        status, out, err = self.cli("get")
        self.assertEqual(status, 0)
        self.assertIn("warning:", err)
        self.assertEqual(json.loads(out), DARK)

    def test_picture_is_copied_and_checked(self):
        picture = os.path.join(self.home, "photo.png")
        wallpaper.write(picture, "#336699", width=8, height=6)
        self.assertEqual(self.cli("set", "wallpaper", picture)[0], 0)
        kept = json.loads(self.cli("get")[1])["wallpaper"]
        self.assertTrue(kept.startswith(self.path("cache", "wallpaper-")))
        os.unlink(picture)
        self.assertTrue(os.path.isfile(kept))
        fake = os.path.join(self.home, "fake.png")
        with open(fake, "w") as handle:
            handle.write("text")
        status, _, err = self.cli("set", "wallpaper", fake)
        self.assertEqual(status, 2)
        self.assertIn("not a PNG or JPEG", err)
        self.assertEqual(self.cli("set", "wallpaper", "/nowhere.png")[0], 1)

    def test_live_apply_is_harmless_twice(self):
        desktop = FakeDesktop(running={"waybar": [(7, ["waybar"])], "mako": [(8, ["mako"])],
                                       "nwg-dock-hyprland": [(9, ["nwg-dock-hyprland", "-i", "44"])]})
        shipped = os.path.join(self.home, "shipped")
        wallpaper.write(os.path.join(shipped, wallpaper.file_name("#7ddb3b", "dark")), "#7ddb3b",
                        width=8, height=6)
        extra = {"CACHE_WALLPAPER_DIR": shipped}
        self.assertEqual(self.cli("apply", "--startup", desktop=desktop, extra=extra)[0], 0)
        self.assertEqual([a[0] for a in desktop.spawned], ["swaybg", "nwg-dock-hyprland"])
        self.assertEqual(desktop.spawned[0][2], os.path.join(shipped, "default-7ddb3b-dark.png"))
        self.assertEqual(desktop.spawned[1], ["nwg-dock-hyprland", "-i", "44"])
        self.assertEqual(desktop.signals, [(7, signal.SIGUSR2)])
        self.assertIn(["hyprctl", "reload"], desktop.commands)
        self.assertIn(["makoctl", "reload"], desktop.commands)
        self.assertEqual(desktop.settings, {"color-scheme": "prefer-dark", "gtk-theme": "adw-gtk3-dark",
                                            "accent-color": "green"})
        desktop.commands, desktop.spawned, desktop.signals, desktop.stopped = [], [], [], []
        self.assertEqual(self.cli("apply", desktop=desktop, extra=extra)[0], 0)
        self.assertEqual((desktop.spawned, desktop.signals, desktop.stopped), ([], [], []))
        self.assertEqual({c[0] for c in desktop.commands}, {"gsettings"})
        self.assertNotIn("set", [c[1] for c in desktop.commands])

    def test_new_wallpaper_replaces_the_old_one(self):
        desktop = FakeDesktop(running={"swaybg": [(5, ["swaybg", "-c", "#000000"])]})
        self.assertEqual(self.cli("set", "wallpaper", "#123456", desktop=desktop)[0], 0)
        self.assertEqual(desktop.spawned, [["swaybg", "-c", "#123456"]])
        self.assertEqual(desktop.stopped, [5])


class Wallpaper(Base):
    def test_png_is_valid(self):
        path = os.path.join(self.home, "w.png")
        wallpaper.write(path, "#7ddb3b", "light", width=40, height=25)
        with open(path, "rb") as handle:
            data = handle.read()
        self.assertEqual(data[:8], b"\x89PNG\r\n\x1a\n")
        self.assertEqual(struct.unpack(">II", data[16:24]), (40, 25))
        length = struct.unpack(">I", data[33:37])[0]
        self.assertEqual(len(zlib.decompress(data[41:41 + length])), 25 * (1 + 40 * 3))

    def test_missing_picture_falls_back(self):
        theme = dict(DARK, wallpaper="/gone.png")
        args, warnings = live.resolve_wallpaper(theme, self.cache, draw=lambda p, a, m: (
            os.makedirs(os.path.dirname(p), exist_ok=True), open(p, "w").close()))
        self.assertEqual(args[0], "-i")
        self.assertIn("default-7ddb3b-dark.png", args[1])
        self.assertEqual(len(warnings), 1)

    def test_bad_build_accent_still_builds(self):
        out = os.path.join(self.home, "out")
        with contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(wallpaper.main(["--out", out, "--accent", "nonsense", "--mode", "dark"]), 0)
        self.assertEqual(os.listdir(out), ["default-7ddb3b-dark.png"])


class Processes(Base):
    def test_wrapped_programs_are_found(self):
        for pid, argv0 in (("12", "/nix/store/a/bin/.waybar-wrapped"), ("13", "waybar"), ("14", "/bin/mako")):
            os.makedirs(os.path.join(self.home, "proc", pid))
            with open(os.path.join(self.home, "proc", pid, "cmdline"), "wb") as handle:
                handle.write(argv0.encode() + b"\0-x\0")
        found = live.find_processes("waybar", os.path.join(self.home, "proc"))
        self.assertEqual([pid for pid, _ in found], [12, 13])
        self.assertEqual(found[0][1][1], "-x")

    def test_lua_quoting(self):
        self.assertEqual(live.lua_string('a "b" \\c'), '"a \\"b\\" \\\\c"')


if __name__ == "__main__":
    unittest.main()
