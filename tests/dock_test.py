"""The dock. Run: python3 -m unittest tests.dock_test"""
import os
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "apps", "dock"))

import docklib  # noqa: E402


def window(cls, address, history, title="w"):
    return {"class": cls, "address": address, "focusHistoryID": history, "title": title, "mapped": True}


class Base(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = folder.name
        self.env = {"HOME": self.root, "XDG_DATA_DIRS": os.path.join(self.root, "share")}
        self.put("share/applications/claude.desktop",
                 "[Desktop Entry]\nName=Claude\nIcon=heap-claude\nExec=/x/chromium --app=https://claude.ai\n"
                 "StartupWMClass=chrome-claude.ai__-Default\n")
        self.put("share/applications/org.gnome.Nautilus.desktop", "[Desktop Entry]\nName=Files\nExec=nautilus\n")

    def put(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)


class Windows(Base):
    def setUp(self):
        super().setUp()
        self.apps = docklib.Apps(self.env)

    def test_windows_are_matched_to_apps_newest_first(self):
        groups = docklib.group_windows(
            [window("chrome-claude.ai__-Default", "0x2", 3), window("chrome-claude.ai__-Default", "0x1", 1),
             window("org.gnome.Nautilus", "0x3", 0), window("nm-applet", "0x4", 2), window("mystery", "0x5", 4)],
            self.apps)
        self.assertEqual([w["address"] for w in groups["claude"]], ["0x1", "0x2"])
        self.assertEqual(sorted(groups), ["claude", "mystery", "org.gnome.Nautilus"])
        self.assertEqual(docklib.focused_app(groups), "org.gnome.Nautilus")
        self.assertEqual(docklib.switch_order(groups), ["org.gnome.Nautilus", "claude", "mystery"])

    def test_pinned_first_then_running_in_the_order_they_appeared(self):
        seen = []
        groups = docklib.group_windows([window("zeta", "0x1", 0)], self.apps)
        self.assertEqual(docklib.dock_items(["claude", "code"], self.apps, groups, seen), ["claude", "zeta"])
        groups = docklib.group_windows([window("zeta", "0x1", 1), window("alpha", "0x2", 0)], self.apps)
        self.assertEqual(docklib.dock_items(["claude"], self.apps, groups, seen), ["claude", "zeta", "alpha"])
        self.assertEqual(docklib.dock_items(["claude"], self.apps, {}, seen), ["claude"])

    def test_dots_raising_and_cycling(self):
        windows = [window("a", "0x1", 0), window("a", "0x2", 5), window("a", "0x3", 2)]
        self.assertEqual(docklib.dots(windows), 3)
        self.assertEqual(docklib.dots(windows * 3), 4)
        self.assertEqual(docklib.raise_order(windows), ["0x2", "0x3", "0x1"])
        self.assertEqual(docklib.next_window(windows), "0x2")
        self.assertIsNone(docklib.next_window(windows[:1]))
        self.assertEqual(docklib.step(0, -1, 3), 2)

    def test_pins_can_be_changed(self):
        docklib.save_pinned(self.env, ["claude"])
        docklib.pin(self.env, "code", True)
        docklib.pin(self.env, "claude", False)
        self.assertEqual(docklib.pinned(self.env), ["code"])


class Words(unittest.TestCase):
    def test_times_and_scrolling(self):
        self.assertEqual(docklib.clock_time(83_000_000), "1:23")
        self.assertEqual(docklib.clock_time(3_723_000_000), "1:02:03")
        self.assertEqual(docklib.marquee_offset(10, 100, 150), 0)
        self.assertEqual(docklib.marquee_offset(1, 300, 150), 0)  # waits before moving
        self.assertEqual(docklib.marquee_offset(3, 300, 150), 30)


class Status(Base):
    def test_network_lists(self):
        found = docklib.parse_wifi(" :40:WPA2:Home\n*:80:WPA2:Home\n :90::Cafe\\: free\n :10:WPA2:\n")
        self.assertEqual([(n["ssid"], n["active"], n["secure"]) for n in found],
                         [("Home", True, True), ("Cafe: free", False, False)])
        self.assertEqual(docklib.parse_devices("loopback:connected (externally):lo\nwifi:connected:Home\n"),
                         ("wifi", "Home"))
        self.assertEqual(docklib.parse_devices("wifi:disconnected:\n"), (None, ""))

    def test_volume(self):
        self.assertEqual(docklib.parse_volume("Volume: 0.45 [MUTED]\n"), (0.45, True))
        self.assertIsNone(docklib.parse_volume("error"))
        self.assertEqual(docklib.volume_icon(0.9, False), "audio-volume-high-symbolic")

    def test_battery_and_lights(self):
        for name, text in (("BAT0/type", "Battery"), ("BAT0/capacity", "55"), ("BAT0/status", "Discharging"),
                           ("BAT0/charge_now", "3000"), ("BAT0/charge_full", "6000"),
                           ("BAT0/current_now", "1500"), ("hid/type", "Battery"), ("hid/scope", "Device"),
                           ("hid/capacity", "3")):
            self.put("power/" + name, text + "\n")
        state = docklib.battery(os.path.join(self.root, "power"))
        self.assertEqual((state["percent"], state["seconds"]), (55, 7200))
        self.assertEqual(docklib.battery_text(state), "On battery, 2 h 00 min left")
        self.put("leds/smc::kbd_backlight/brightness", "51")
        self.put("leds/smc::kbd_backlight/max_brightness", "255")
        self.assertEqual(docklib.light(os.path.join(self.root, "leds"), "*kbd_backlight*"),
                         ("smc::kbd_backlight", 0.2))


if __name__ == "__main__":
    unittest.main()
