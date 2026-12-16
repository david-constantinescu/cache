"""The top bar. Run: python3 -m unittest tests.bar_test"""
import os
import sys
import tempfile
import unittest

sys.dont_write_bytecode = True
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "apps", "bar"))

import barlib  # noqa: E402


class Bar(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = folder.name
        self.env = {"HOME": self.root, "XDG_DATA_DIRS": os.path.join(self.root, "share")}
        self.put("share/applications/claude.desktop",
                 "[Desktop Entry]\nName=Claude\nIcon=heap-claude\nExec=/x/chromium --app=https://claude.ai\n"
                 "StartupWMClass=chrome-claude.ai__-Default\n")
        self.put("share/icons/hicolor/scalable/apps/heap-claude.svg", "<svg/>")

    def put(self, name, text):
        path = os.path.join(self.root, name)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write(text)

    def test_config_lists_installed_pins_only(self):
        settings, missing = barlib.config(self.env)
        self.assertEqual(len([k for k in settings if k.startswith("image#")]), 1)
        self.assertIn("code", missing)
        self.assertEqual(settings["modules-left"][0], "custom/apps")
        self.assertIn("chrome-claude.ai__-Default", settings["wlr/taskbar"]["ignore-list"])
        self.assertNotIn("hyprland/workspaces", settings["modules-left"])

    def test_web_app_windows_are_found(self):
        classes = barlib.window_classes("claude", barlib.entry(self.env, "claude"))
        clients = [{"class": "chrome-claude.ai__-Default", "address": "0x2", "focusHistoryID": 3},
                   {"class": "chrome-claude.ai__-Default", "address": "0x1", "focusHistoryID": 1},
                   {"class": "firefox", "address": "0x3", "focusHistoryID": 0}]
        self.assertEqual(barlib.find_window(clients, classes), "0x1")
        self.assertIsNone(barlib.find_window([], classes))

    def test_pins_can_be_changed(self):
        barlib.save_pinned(self.env, ["claude"])
        self.assertEqual(barlib.pinned(self.env), ["claude"])


if __name__ == "__main__":
    unittest.main()
