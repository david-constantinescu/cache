"""The parts that only the Fedora edition uses. Runs anywhere, like the other tests."""
import json
import os
import subprocess
import sys
import tempfile
import types
import unittest
import importlib.util

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for part in ("installer", "welcome", "store"):
    sys.path.insert(0, os.path.join(ROOT, "apps", part))

import autoupdate  # noqa: E402
import model  # noqa: E402


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, os.path.join(ROOT, path))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


store_system = load("store_system", "apps/store/system.py")


class Progress(unittest.TestCase):
    def test_copying_moves_the_bar(self):
        progress = model.InstallProgress()
        progress.feed("STEP 5/7 Installing HeapOS")
        start = progress.fraction
        progress.feed("PROGRESS 50")
        half = progress.fraction
        progress.feed("PROGRESS 100")
        self.assertLess(start, half)
        self.assertLess(half, progress.fraction)


class Names(unittest.TestCase):
    def test_copies_follow_the_installed_apps(self):
        sys.path.insert(0, os.path.join(ROOT, "apps", "dock"))
        import names
        with tempfile.TemporaryDirectory() as folder:
            apps, copies = os.path.join(folder, "apps"), os.path.join(folder, "copies")
            os.mkdir(apps)
            os.mkdir(copies)
            for app_id, name in (("org.gnome.Ptyxis", "Ptyxis"), ("htop", "Htop"), ("plain", "plain")):
                with open(os.path.join(apps, app_id + ".desktop"), "w") as handle:
                    handle.write("[Desktop Entry]\nName=%s\nExec=x\n" % name)
            with open(os.path.join(copies, "mine.desktop"), "w") as handle:
                handle.write("[Desktop Entry]\nName=Mine\n")
            names.refresh([apps], copies, ["htop"])
            self.assertEqual(sorted(os.listdir(copies)), ["htop.desktop", "mine.desktop", "org.gnome.Ptyxis.desktop"])
            with open(os.path.join(copies, "htop.desktop")) as handle:
                self.assertIn("NoDisplay=true", handle.read())
            os.remove(os.path.join(apps, "org.gnome.Ptyxis.desktop"))  # uninstalled
            names.refresh([apps], copies, [])
            self.assertEqual(sorted(os.listdir(copies)), ["htop.desktop", "mine.desktop"])


class Kernels(unittest.TestCase):
    def test_restart_is_due_only_for_a_newer_kernel(self):
        with tempfile.TemporaryDirectory() as folder:
            for version in ("7.3.9-300.fc45.x86_64", "7.3.10-300.fc45.x86_64"):
                os.mkdir(os.path.join(folder, version))
            self.assertTrue(autoupdate.newer_kernel("7.3.9-300.fc45.x86_64", folder))
            self.assertFalse(autoupdate.newer_kernel("7.3.10-300.fc45.x86_64", folder))


class Manifest(unittest.TestCase):
    def test_included_and_added_apps_come_from_rpm(self):
        with tempfile.TemporaryDirectory() as folder:
            catalog = os.path.join(folder, "catalog.json")
            with open(catalog, "w") as handle:
                json.dump({"apps": [{"id": "gimp", "rpm": "gimp"}, {"id": "vlc", "rpm": "vlc"},
                                    {"id": "spotify"}]}, handle)
            run = lambda *a, **k: types.SimpleNamespace(stdout="gimp\nvlc\nbash\n")
            manifest = store_system.rpm_manifest(["vlc", "gone"], catalog, run)
            self.assertEqual(manifest, {"included": {"gimp": "gimp"}, "added": {"vlc": "vlc"}})


class Engine(unittest.TestCase):
    def test_the_fedora_installer_is_valid_shell(self):
        with open(os.path.join(ROOT, "scripts/install.sh")) as shared:
            code = [line for line in shared.read().splitlines() if line != 'main "$@"']
        with open(os.path.join(ROOT, "fedora/scripts/install-system.sh")) as fedora:
            code += fedora.read().splitlines()
        result = subprocess.run(["bash", "-n"], input="\n".join(code + ['main "$@"', ""]),
                                text=True, capture_output=True)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_catalog_keeps_nix_names_on_the_nix_edition(self):
        catalog = load("store_catalog", "apps/store/catalog.py").Catalog.load()
        self.assertEqual(catalog.get("gimp").nix, "gimp")


if __name__ == "__main__":
    unittest.main()
