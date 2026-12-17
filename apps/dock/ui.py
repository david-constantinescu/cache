"""The dock window."""
import os
import time

from gi.repository import Adw, Gdk, Gio, GLib, Gtk, Gtk4LayerShell as Layer

import docklib
import hypr
import media
from panel import Panel, command
from switcher import Switcher
from widgets import Battery, Dots, Marquee, Progress, app_image, icon_button

HERE = os.path.dirname(os.path.abspath(__file__))
ICON_SIZE = 26


class AppButton(Gtk.Button):
    def __init__(self, dock, app_id):
        super().__init__(valign=Gtk.Align.CENTER)
        self.dock, self.app_id = dock, app_id
        self.add_css_class("app")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        self.dots = Dots()
        box.append(self.dots)
        box.append(app_image(dock.apps, app_id, ICON_SIZE))
        self.set_child(box)
        self.connect("clicked", lambda _b: dock.open_app(app_id))
        for button, action in ((2, lambda: hypr.launch(app_id)), (3, self.menu)):
            click = Gtk.GestureClick(button=button)
            click.connect("pressed", lambda _g, _n, _x, _y, act=action: act())
            self.add_controller(click)

    def show_state(self, windows, focused):
        self.dots.set_count(docklib.dots(windows))
        if focused:
            self.add_css_class("focused")
        else:
            self.remove_css_class("focused")
        name = self.dock.apps.name(self.app_id)
        count = len(windows)
        self.set_tooltip_text(name if count < 2 else "%s, %d windows" % (name, count))
        self.update_property([Gtk.AccessibleProperty.LABEL],
                             ["%s, %d open windows" % (name, count) if count else name])

    def menu(self):
        popover = Gtk.Popover(has_arrow=False)
        popover.add_css_class("panel")
        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        popover.set_child(box)

        def item(text, action):
            button = Gtk.Button(label=text)
            button.add_css_class("flat")
            button.get_child().set_xalign(0)
            button.get_child().set_max_width_chars(36)
            button.get_child().set_ellipsize(3)  # at the end
            button.connect("clicked", lambda _b: (popover.popdown(), action()))
            box.append(button)

        windows = self.dock.groups.get(self.app_id, [])
        for window in windows:
            item(window.get("title") or self.dock.apps.name(self.app_id),
                 lambda address=window["address"]: hypr.focus(address))
        if windows:
            box.append(Gtk.Separator())
        if self.dock.apps.installed(self.app_id):
            item("New Window", lambda: hypr.launch(self.app_id))
            kept = self.app_id in docklib.pinned(os.environ)
            item("Remove from Dock" if kept else "Keep in Dock",
                 lambda: (docklib.pin(os.environ, self.app_id, not kept), self.dock.refresh()))
        if windows:
            item("Quit", lambda: [hypr.close(w["address"]) for w in windows])
        popover.set_parent(self)
        popover.connect("closed", lambda p: GLib.idle_add(p.unparent))
        popover.popup()


class NowPlaying(Gtk.Box):
    """Album picture, scrolling title, previous / play / next, and where the track is."""

    def __init__(self):
        super().__init__(spacing=8, valign=Gtk.Align.CENTER, visible=False)
        self.add_css_class("media")
        self.state, self.art_url, self.player = None, None, None
        self.art = Gtk.Image.new_from_icon_name("audio-x-generic-symbolic")
        self.art.set_pixel_size(34)
        self.art.set_overflow(Gtk.Overflow.HIDDEN)
        self.art.add_css_class("art")
        self.append(self.art)
        column = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, width_request=220)
        top = Gtk.Box(spacing=2)
        self.title = Marquee(150)
        top.append(self.title)
        self.previous = icon_button("media-skip-backward-symbolic", "Previous",
                                    lambda: self.player.send("Previous"))
        self.play = icon_button("media-playback-start-symbolic", "Play or pause",
                                lambda: self.player.send("PlayPause"))
        self.next = icon_button("media-skip-forward-symbolic", "Next", lambda: self.player.send("Next"))
        for button in (self.previous, self.play, self.next):
            top.append(button)
        bottom = Gtk.Box(spacing=6)
        self.elapsed = Gtk.Label()
        self.length = Gtk.Label()
        self.progress = Progress(lambda share: self.state and self.player.seek(self.state, share))
        for widget in (self.elapsed, self.progress, self.length):
            bottom.append(widget)
        self.elapsed.add_css_class("time")
        self.length.add_css_class("time")
        column.append(top)
        column.append(bottom)
        self.append(column)

    def show_state(self, state):
        self.state = state
        self.set_visible(state is not None)
        if state is None:
            return
        self.title.set_text(state["title"])
        self.play.set_icon_name("media-playback-%s-symbolic" % ("pause" if state["playing"] else "start"))
        self.previous.set_sensitive(state["previous"])
        self.next.set_sensitive(state["next"])
        length = state["length"]
        self.elapsed.set_label(docklib.clock_time(state["position"]))
        self.length.set_label(docklib.clock_time(length) if length else "--:--")
        self.progress.set_share(state["position"] / length if length else 0)
        if state["art"] != self.art_url:
            self.art_url = url = state["art"]
            cache = os.path.join(GLib.get_user_cache_dir(), "heap", "art")

            def show(path):
                if url != self.art_url:
                    return
                if path:
                    self.art.set_from_file(path)
                else:
                    self.art.set_from_icon_name("audio-x-generic-symbolic")

            media.art_file(url, cache, show)


class Status(Gtk.Button):
    """Network, Bluetooth, sound and battery in one; opens the control center."""

    def __init__(self):
        super().__init__(valign=Gtk.Align.CENTER)
        self.add_css_class("status")
        box = Gtk.Box(spacing=10)
        self.network = Gtk.Image.new_from_icon_name("network-offline-symbolic")
        self.bluetooth = Gtk.Image.new_from_icon_name("bluetooth-active-symbolic")
        self.bluetooth.set_visible(False)
        self.sound = Gtk.Image.new_from_icon_name("audio-volume-high-symbolic")
        self.battery = Battery()
        for widget in (self.network, self.bluetooth, self.sound, self.battery):
            box.append(widget)
        self.set_child(box)
        self.set_tooltip_text("Control Center")
        self.update_property([Gtk.AccessibleProperty.LABEL], ["Control Center"])
        self.panel = Panel(self.refresh)
        self.panel.set_parent(self)
        self.connect("clicked", lambda _b: self.panel.popup())
        self.rounds = 0
        self.refresh()
        GLib.timeout_add_seconds(3, self._tick)

    def _tick(self):
        self.rounds += 1
        self.refresh()
        return True

    def refresh(self):
        command(["nmcli", "-t", "-f", "TYPE,STATE,CONNECTION", "device"], self._show_network)
        command(["wpctl", "get-volume", "@DEFAULT_AUDIO_SINK@"], self._show_sound)
        if self.rounds % 3 == 0:
            command(["bluetoothctl", "devices", "Connected"],
                    lambda ok, out, _e: self.bluetooth.set_visible(ok and out.startswith("Device ")))
        self.battery.set_state(docklib.battery())

    def _show_network(self, _ok, out, _err):
        kind, _name = docklib.parse_devices(out)
        if kind == "ethernet":
            self.network.set_from_icon_name("network-wired-symbolic")
        elif kind == "wifi":
            command(["nmcli", "-t", "-f", "IN-USE,SIGNAL,SECURITY,SSID", "device", "wifi", "list", "--rescan", "no"],
                    self._show_signal)
        elif kind:
            self.network.set_from_icon_name("network-cellular-signal-good-symbolic")
        else:
            self.network.set_from_icon_name("network-offline-symbolic")

    def _show_signal(self, _ok, out, _err):
        used = next((n for n in docklib.parse_wifi(out) if n["active"]), None)
        level = docklib.signal_level(used["signal"]) if used else "good"
        self.network.set_from_icon_name("network-wireless-signal-%s-symbolic" % level)

    def _show_sound(self, _ok, out, _err):
        state = docklib.parse_volume(out)
        if state:
            self.sound.set_from_icon_name(docklib.volume_icon(*state))


class Dock(Adw.Application):
    def __init__(self):
        super().__init__(application_id="org.heapos.Dock")
        self.apps = docklib.Apps(os.environ)
        self.groups, self.seen, self.shown, self.buttons = {}, [], None, {}
        self.window = None

    def do_startup(self):
        Adw.Application.do_startup(self)
        Adw.StyleManager.get_default().set_color_scheme(Adw.ColorScheme.FORCE_DARK)  # as its own css is
        for name, run in (("switch-next", lambda: self.switcher.move(1)),
                          ("switch-prev", lambda: self.switcher.move(-1)),
                          ("switch-commit", lambda: self.switcher.commit()),
                          ("switch-windows", self.cycle_windows)):
            action = Gio.SimpleAction.new(name, None)
            action.connect("activate", lambda _a, _p, act=run: self.window and act())
            self.add_action(action)

    def do_activate(self):
        if self.window:
            return
        self._load_style()
        self.window = Gtk.ApplicationWindow(application=self, title="Dock")
        self.window.add_css_class("dock")
        Layer.init_for_window(self.window)
        Layer.set_namespace(self.window, "heap-dock")
        Layer.set_layer(self.window, Layer.Layer.TOP)  # hidden behind fullscreen windows
        for edge in (Layer.Edge.TOP, Layer.Edge.LEFT, Layer.Edge.RIGHT):
            Layer.set_anchor(self.window, edge, True)
        Layer.auto_exclusive_zone_enable(self.window)
        Layer.set_keyboard_mode(self.window, Layer.KeyboardMode.ON_DEMAND)

        bar = Gtk.Box()
        bar.append(icon_button("view-app-grid-symbolic", "All apps", lambda: hypr.run("heap-apps"), "launchpad"))
        self.icons = Gtk.Box()
        # takes the room that is left; with very many apps open the icons scroll instead of pushing
        bar.append(Gtk.ScrolledWindow(child=self.icons, hexpand=True, vscrollbar_policy=Gtk.PolicyType.NEVER,
                                      hscrollbar_policy=Gtk.PolicyType.EXTERNAL))
        self.playing = NowPlaying()
        bar.append(self.playing)
        bar.append(Status())
        bar.append(self._clock())  # in the corner, as on a Mac: there is no room for it in the middle
        self.window.set_child(bar)

        self.switcher = Switcher(self, lambda: self.apps, self._fresh_groups)
        try:
            self.playing.player = media.Media(self.playing.show_state)
        except GLib.Error:
            pass  # no session bus: no player
        self.events = hypr.Events(self.refresh)
        self.installed = Gio.AppInfoMonitor.get()
        self.installed.connect("changed", lambda _m: self._reindex())
        self.pins = self._watch(docklib.user_file(os.environ), self.refresh)
        self.refresh()
        self.window.present()

    # ---- looks

    def _load_style(self):
        display = Gdk.Display.get_default()
        base = Gtk.CssProvider()
        base.load_from_path(os.path.join(HERE, "style.css"))
        Gtk.StyleContext.add_provider_for_display(display, base, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)
        # the accent colour chosen in Settings, written by heap-theme
        path = os.path.join(GLib.get_user_config_dir(), "heap", "dock.css")
        colours = Gtk.CssProvider()
        Gtk.StyleContext.add_provider_for_display(display, colours, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION + 1)

        def load():
            if os.path.isfile(path):
                colours.load_from_path(path)

        load()
        self.theme_watch = self._watch(path, load)

    def _watch(self, path, changed):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        monitor = Gio.File.new_for_path(path).monitor_file(Gio.FileMonitorFlags.WATCH_MOVES, None)
        monitor.connect("changed", lambda *_: changed())
        return monitor

    def _clock(self):
        button = Gtk.Button(valign=Gtk.Align.CENTER)
        button.add_css_class("clock")
        popover = Gtk.Popover(has_arrow=False, child=Gtk.Calendar())
        popover.add_css_class("panel")
        popover.set_parent(button)
        button.connect("clicked", lambda _b: popover.popup())

        def tick():
            button.set_label(time.strftime("%a %d %b  %H:%M"))
            return True

        tick()
        GLib.timeout_add_seconds(5, tick)
        return button

    # ---- windows and apps

    def _reindex(self):
        self.apps = docklib.Apps(os.environ)
        self.shown = None
        self.refresh()

    def _fresh_groups(self):
        self.refresh()
        return self.groups

    def refresh(self):
        self.groups = docklib.group_windows(hypr.clients(), self.apps)
        pins = docklib.pinned(os.environ)
        items = docklib.dock_items(pins, self.apps, self.groups, self.seen)
        if items != self.shown:
            self.shown = list(items)
            while (child := self.icons.get_first_child()) is not None:
                self.icons.remove(child)
            self.buttons = {}
            for number, app_id in enumerate(items):
                if number and app_id not in pins and items[number - 1] in pins:
                    self.icons.append(Gtk.Separator(orientation=Gtk.Orientation.VERTICAL))
                self.buttons[app_id] = AppButton(self, app_id)
                self.icons.append(self.buttons[app_id])
        active = docklib.focused_app(self.groups)
        for app_id, button in self.buttons.items():
            button.show_state(self.groups.get(app_id, []), app_id == active)

    def open_app(self, app_id):
        """A click on a dock icon, as on a Mac: start it, or bring all its windows forward."""
        self.refresh()
        windows = self.groups.get(app_id)
        if not windows:
            if self.apps.installed(app_id):
                hypr.launch(app_id)
        elif docklib.focused_app(self.groups) == app_id:
            self.cycle_windows()
        else:
            for address in docklib.raise_order(windows):
                hypr.focus(address)

    def cycle_windows(self):
        self.refresh()
        active = docklib.focused_app(self.groups)
        address = docklib.next_window(self.groups.get(active, [])) if active else None
        if address:
            hypr.focus(address)
