"""The control center: one panel for network, Bluetooth, sound, light and power."""
import os

from gi.repository import Gio, GLib, Gtk, Pango

import docklib
import hypr
from widgets import icon_button

LIGHTS = "/sys/class/backlight"
LEDS = "/sys/class/leds"


def command(argv, done=None, text=None):
    """Run argv without freezing the dock; done(ok, stdout, stderr)."""
    try:
        process = Gio.Subprocess.new(argv, Gio.SubprocessFlags.STDIN_PIPE | Gio.SubprocessFlags.STDOUT_PIPE
                                     | Gio.SubprocessFlags.STDERR_PIPE)
    except GLib.Error as error:
        if done:
            done(False, "", error.message)
        return

    def finished(source, result):
        try:
            _ok, out, err = source.communicate_utf8_finish(result)
        except GLib.Error as error:
            out, err = "", error.message
        if done:
            done(source.get_successful(), out or "", err or "")

    process.communicate_utf8_async(text or "", None, finished)


class Follow:
    """Run a program that prints a line when something changes, and call changed() for the lines that matter."""

    def __init__(self, argv, matters, changed):
        self.argv, self.matters, self.changed = argv, matters, changed
        self.pending = None
        self._start()

    def _start(self):
        launcher = Gio.SubprocessLauncher.new(Gio.SubprocessFlags.STDOUT_PIPE | Gio.SubprocessFlags.STDERR_SILENCE)
        launcher.setenv("LC_ALL", "C.UTF-8", True)  # the lines are read by us, not by people
        try:
            self.process = launcher.spawnv(self.argv)
        except GLib.Error:
            return False  # not on this computer: the slow round still looks
        self.lines = Gio.DataInputStream.new(self.process.get_stdout_pipe())
        self._next()
        return False

    def _next(self):
        self.lines.read_line_async(GLib.PRIORITY_DEFAULT_IDLE, None, self._line)

    def _line(self, stream, result):
        try:
            line, _length = stream.read_line_finish_utf8(result)
        except GLib.Error:
            line = None
        if line is None:  # it ended, for instance with the sound server: try again shortly
            GLib.timeout_add_seconds(10, self._start)
            return
        if self.matters(line) and self.pending is None:
            self.pending = GLib.timeout_add(200, self._fire)  # changes come in bursts
        self._next()

    def _fire(self):
        self.pending = None
        self.changed()
        return False


def label(text, *classes, **options):
    widget = Gtk.Label(label=text, xalign=0, **options)
    for name in classes:
        widget.add_css_class(name)
    return widget


class Tile(Gtk.Box):
    """An on/off tile: round icon button, name and state, optionally a way to more."""

    def __init__(self, icon, title, toggle, more=None):
        super().__init__(spacing=8, hexpand=True)
        self.add_css_class("tile")
        self.button = Gtk.ToggleButton(icon_name=icon, valign=Gtk.Align.CENTER, tooltip_text=title)
        self.button.update_property([Gtk.AccessibleProperty.LABEL], [title])
        self.button.add_css_class("round")
        self.handler = self.button.connect("toggled", lambda b: toggle(b.get_active()))
        texts = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, hexpand=True)
        texts.append(label(title, "tile-title"))
        self.detail = label("", "dim", ellipsize=Pango.EllipsizeMode.END, max_width_chars=14)
        texts.append(self.detail)
        self.append(self.button)
        self.append(texts)
        if more:
            self.append(icon_button("go-next-symbolic", "%s settings" % title, more))

    def show_state(self, on, detail):
        self.button.handler_block(self.handler)
        self.button.set_active(on)
        self.button.handler_unblock(self.handler)
        self.detail.set_label(detail)


class Slider(Gtk.Box):
    def __init__(self, title, icon, changed, mute=None):
        super().__init__(orientation=Gtk.Orientation.VERTICAL)
        self.add_css_class("card")
        self.append(label(title, "tile-title"))
        row = Gtk.Box(spacing=8)
        if mute:
            self.icon = icon_button(icon, "Mute", mute)
        else:
            self.icon = Gtk.Image.new_from_icon_name(icon)
            self.icon.set_size_request(28, 28)
        row.append(self.icon)
        self.scale = Gtk.Scale.new_with_range(Gtk.Orientation.HORIZONTAL, 0, 100, 5)
        self.scale.set_hexpand(True)
        self.scale.update_property([Gtk.AccessibleProperty.LABEL], [title])
        self.handler = self.scale.connect("value-changed", lambda s: changed(int(s.get_value())))
        row.append(self.scale)
        self.append(row)

    def show_value(self, percent):
        if self.scale.get_state_flags() & Gtk.StateFlags.ACTIVE:
            return  # the user is dragging it
        self.scale.handler_block(self.handler)
        self.scale.set_value(percent)
        self.scale.handler_unblock(self.handler)


class Panel(Gtk.Popover):
    def __init__(self, status_changed, dnd_changed=None):
        super().__init__(has_arrow=False, position=Gtk.PositionType.BOTTOM, halign=Gtk.Align.END)
        self.add_css_class("panel")
        self.status_changed = status_changed
        self.stack = Gtk.Stack(transition_type=Gtk.StackTransitionType.SLIDE_LEFT_RIGHT, vhomogeneous=False)
        self.stack.set_size_request(320, -1)
        self.stack.add_named(self._main_page(), "main")
        self.stack.add_named(self._wifi_page(), "wifi")
        self.set_child(self.stack)
        self.connect("map", lambda _w: self._opened())

    # ---- pages

    def _main_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        grid = Gtk.Grid(column_spacing=8, row_spacing=8, column_homogeneous=True)
        self.wifi = Tile("network-wireless-symbolic", "Wi-Fi", self._set_wifi, self._open_wifi)
        self.bluetooth = Tile("bluetooth-active-symbolic", "Bluetooth", self._set_bluetooth,
                              lambda: self._leave("blueman-manager"))
        self.dnd = Tile("notifications-disabled-symbolic", "Do Not Disturb", self._set_dnd)
        shot = Gtk.Button(hexpand=True)
        inside = Gtk.Box(spacing=8)
        picture = Gtk.Image.new_from_icon_name("applets-screenshooter-symbolic")
        picture.set_size_request(32, 32)
        inside.append(picture)
        inside.append(label("Screenshot", "tile-title"))
        shot.set_child(inside)
        shot.add_css_class("tile")
        shot.connect("clicked", lambda _b: self._leave("heap-screenshot area"))
        for tile, column, row in ((self.wifi, 0, 0), (self.bluetooth, 1, 0), (self.dnd, 0, 1), (shot, 1, 1)):
            grid.attach(tile, column, row, 1, 1)
        page.append(grid)
        self.screen = Slider("Display", "display-brightness-symbolic", lambda v: self._set_light(LIGHTS, "*", max(1, v)))
        self.keys = Slider("Keyboard light", "keyboard-brightness-symbolic",
                           lambda v: self._set_light(LEDS, "*kbd_backlight*", v))
        self.sound = Slider("Sound", "audio-volume-high-symbolic", self._set_volume, self._mute)
        for slider in (self.screen, self.keys, self.sound):
            page.append(slider)
        self.power_line = label("", "dim")
        page.append(self.power_line)

        return page

    def _wifi_page(self):
        page = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=8)
        head = Gtk.Box(spacing=8)
        head.append(icon_button("go-previous-symbolic", "Back", lambda: self.stack.set_visible_child_name("main")))
        head.append(label("Wi-Fi networks", "tile-title", hexpand=True))
        self.spinner = Gtk.Spinner()
        head.append(self.spinner)
        page.append(head)
        self.networks = Gtk.ListBox(selection_mode=Gtk.SelectionMode.NONE)
        self.networks.add_css_class("card")
        self.networks.connect("row-activated", lambda _l, row: self._join(row.ssid))
        scroller = Gtk.ScrolledWindow(hscrollbar_policy=Gtk.PolicyType.NEVER, max_content_height=300,
                                      propagate_natural_height=True, child=self.networks)
        page.append(scroller)
        self.wifi_note = label("", "dim", wrap=True, max_width_chars=36)
        page.append(self.wifi_note)
        more = Gtk.Button(label="Network settings…")
        more.connect("clicked", lambda _b: self._leave("nm-connection-editor"))
        page.append(more)
        return page

    # ---- reading the state

    def _opened(self):
        self.stack.set_visible_child_name("main")
        self.refresh()

    def refresh(self):
        command(["nmcli", "-t", "-f", "WIFI", "general"], self._show_wifi)
        command(["bluetoothctl", "show"], self._show_bluetooth)
        command(["makoctl", "mode"], lambda ok, out, _e: self.dnd.show_state(
            "do-not-disturb" in out.split(), "On" if "do-not-disturb" in out.split() else "Off"))
        command(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], self._show_volume)
        for slider, root, pattern in ((self.screen, LIGHTS, "*"), (self.keys, LEDS, "*kbd_backlight*")):
            state = docklib.light(root, pattern)
            slider.set_visible(state is not None)
            if state:
                slider.show_value(state[1] * 100)
        battery = docklib.battery()
        self.power_line.set_visible(battery is not None)
        if battery:
            self.power_line.set_label("Battery %d%% · %s" % (battery["percent"], docklib.battery_text(battery)))

    def _show_wifi(self, ok, out, _err):
        on = ok and out.strip() == "enabled"

        def name(_ok, devices, _e):
            kind, connection = docklib.parse_devices(devices)
            self.wifi.show_state(on, (connection if kind == "wifi" else "Not connected") if on else "Off")

        command(["nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "device"], name)

    def _show_bluetooth(self, ok, out, _err):
        on = "Powered: yes" in out
        self.bluetooth.set_sensitive(ok and "Controller" in out)
        if not (ok and "Controller" in out):
            self.bluetooth.show_state(False, "Not available")
            return

        def devices(_ok, listing, _e):
            names = [line.split(" ", 2)[2] for line in listing.splitlines() if line.startswith("Device ")]
            self.bluetooth.show_state(on, (names[0] if names else "On") if on else "Off")

        command(["bluetoothctl", "devices", "Connected"], devices)

    def _show_volume(self, _ok, out, _err):
        state = docklib.parse_volume(out)
        self.sound.set_visible(state is not None)
        if state:
            self.sound.show_value(min(1.0, state[0]) * 100)
            self.sound.icon.set_icon_name(docklib.volume_icon(*state))

    # ---- changing it

    def _later(self):
        GLib.timeout_add(600, lambda: (self.refresh(), self.status_changed(), False)[2])

    def _set_wifi(self, on):
        command(["nmcli", "radio", "wifi", "on" if on else "off"], lambda *_: self._later())

    def _set_bluetooth(self, on):
        command(["bluetoothctl", "power", "on" if on else "off"], lambda *_: self._later())

    def _set_dnd(self, on):
        command(["makoctl", "mode", "-a" if on else "-r", "do-not-disturb"], lambda *_: self._later())

    def _set_volume(self, percent):
        command(["wpctl", "set-volume", "@DEFAULT_AUDIO_SINK@", "%d%%" % percent])
        command(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "0"], lambda *_: self.status_changed())

    def _mute(self):
        command(["wpctl", "set-mute", "@DEFAULT_AUDIO_SINK@", "toggle"], lambda *_: self._later())

    def _set_light(self, root, pattern, percent):
        state = docklib.light(root, pattern)
        if state:
            command(["brightnessctl", "-q", "-d", state[0], "set", "%d%%" % percent])

    def _open_wifi(self):
        self.stack.set_visible_child_name("wifi")
        self.wifi_note.set_label("")
        self._scan("auto")

    def _scan(self, rescan):
        self.spinner.start()
        command(["nmcli", "-t", "-f", "IN-USE,SIGNAL,SECURITY,SSID", "device", "wifi", "list", "--rescan", rescan],
                self._show_networks)

    def _show_networks(self, ok, out, err):
        self.spinner.stop()
        self.networks.remove_all()
        found = docklib.parse_wifi(out)
        for network in found:
            row = Gtk.ListBoxRow()
            row.ssid = network["ssid"]
            box = Gtk.Box(spacing=8)
            box.append(Gtk.Image.new_from_icon_name(
                "network-wireless-signal-%s-symbolic" % docklib.signal_level(network["signal"])))
            box.append(label(network["ssid"], hexpand=True, ellipsize=Pango.EllipsizeMode.END))
            if network["secure"]:
                box.append(Gtk.Image.new_from_icon_name("network-wireless-encrypted-symbolic"))
            if network["active"]:
                box.append(Gtk.Image.new_from_icon_name("object-select-symbolic"))
            row.set_child(box)
            self.networks.append(row)
        if not found:
            self.wifi_note.set_label(err.strip() if not ok else "No networks found. Is Wi-Fi on?")

    def _join(self, ssid):
        self.spinner.start()
        self.wifi_note.set_label("Connecting to %s…" % ssid)

        def done(ok, _out, err):
            self.spinner.stop()
            self.wifi_note.set_label("Connected to %s." % ssid if ok else
                                     "Could not connect to %s. %s" % (ssid, err.strip().replace("Error: ", "")))
            self._scan("no")
            self.status_changed()

        # a network that needs a password brings up NetworkManager's own password window
        command(["nmcli", "device", "wifi", "connect", ssid], done)

    def _leave(self, line):
        self.popdown()
        hypr.run(line)
