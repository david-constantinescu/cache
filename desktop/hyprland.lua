-- HeapOS desktop: floating windows that open maximized, accent colour, light effects.
-- Your own additions go in ~/.config/heap/hyprland.lua (loaded last).
local home = os.getenv("HOME") or ""

local function read(path, fallback)
  local f = io.open(path)
  if not f then return fallback end
  local line = f:read("l")
  f:close()
  if line == nil or line == "" then return fallback end
  return line
end

-- written by heap-theme: return { natural_mouse = false, natural_touchpad = true, ... }
local ok, colors = pcall(dofile, home .. "/.config/heap/hypr-colors.lua")
if not ok or type(colors) ~= "table" then colors = {} end

hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })

hl.env("XCURSOR_THEME", "Adwaita")
hl.env("XCURSOR_SIZE", "24")

-- the USB stick: the installer opens by itself, nothing locks, no first-boot guide
local live = io.open("/etc/heap-live", "r")
if live then live:close() end

hl.on("hyprland.start", function()
  for _, c in ipairs({
    "heap-theme apply --startup",
    "mako",
    "swayosd-server",
    "nm-applet --indicator",
    "udiskie --no-tray -c /etc/xdg/udiskie/config.yml",
    "wl-paste --watch cliphist store",
    "heap-apps --daemon",
  }) do
    hl.exec_cmd("uwsm app -- " .. c)
  end
  hl.exec_cmd("systemctl --user start heap-polkit.service heap-dock.service")
  hl.exec_cmd("xdg-user-dirs-update")
  if live then
    hl.exec_cmd("uwsm app -- heap-installer")
  else
    hl.exec_cmd("uwsm app -- hypridle -c /etc/xdg/hypr/hypridle.conf")
    hl.exec_cmd("uwsm app -- heap-welcome --if-first-run")
  end
end)

hl.config({
  general = {
    gaps_in = 4, gaps_out = 8, border_size = 1,
    -- a plain hairline; the window in use is told apart by its deeper shadow, as on a Mac
    col = { active_border = "rgba(5a5a5fff)", inactive_border = "rgba(3a3a3eff)" },
  },
  decoration = {
    rounding = 10, blur = { enabled = true, size = 3, passes = 1 },
    shadow = { enabled = true, range = 22, render_power = 3, color = "rgba(00000099)", color_inactive = "rgba(00000044)" },
  },
  animations = { enabled = true },
  input = {
    kb_layout = read("/etc/heap-keyboard", "us"), follow_mouse = 2, -- a window gets the keyboard when clicked, not when pointed at
    natural_scroll = colors.natural_mouse == true,                -- a mouse scrolls the usual way
    touchpad = { natural_scroll = colors.natural_touchpad ~= false }, -- a trackpad as on a Mac
  },
  misc = { disable_hyprland_logo = true, force_default_wallpaper = 0, focus_on_activate = true },
})

hl.window_rule({ name = "float-all", match = { class = ".*" }, float = true })
-- new windows fill the screen under the dock; all stay that size however many are open
hl.window_rule({
  name = "open-full", match = { class = "negative:polkit-(gnome|mate)-authentication-agent-1", modal = false },
  size = "monitor_w monitor_h-44", move = "0 44",
})
hl.window_rule({ name = "password-window", match = { class = "polkit-(gnome|mate)-authentication-agent-1" }, center = true })

local m = "SUPER"
local function run(keys, cmd, opts) hl.bind(keys, hl.dsp.exec_cmd(cmd), opts) end
run(m .. " + SPACE", "heap-launcher")
run(m .. " + A", "heap-launcher")
run(m .. " + T", "uwsm app -- ptyxis")
run(m .. " + E", "uwsm app -- nautilus")
run(m .. " + S", "uwsm app -- heap-store")
run(m .. " + comma", "uwsm app -- heap-settings")
-- the USB stick has no password, so locking it would leave no way back in
if not live then
  run(m .. " + L", "hyprlock -c /etc/xdg/hypr/hyprlock.conf")
end
run(m .. " + Escape", "heap-power")
run(m .. " + SHIFT + V", "heap-clipboard")
run("Print", "heap-screenshot")
run(m .. " + SHIFT + S", "heap-screenshot area")
hl.bind(m .. " + Q", hl.dsp.window.close())
hl.bind(m .. " + F", hl.dsp.window.fullscreen())
hl.bind(m .. " + V", hl.dsp.window.float({ action = "toggle" }))
-- switching apps as on a Mac: hold Alt or Super, press Tab, let go. ` cycles one app's windows
local function dock(action) return "gapplication action org.heapos.Dock " .. action end
for _, mod in ipairs({ "ALT", m }) do
  run(mod .. " + TAB", dock("switch-next"), { repeating = true })
  run(mod .. " + SHIFT + TAB", dock("switch-prev"), { repeating = true })
  run(mod .. " + grave", dock("switch-windows"))
end
hl.bind("ALT + F4", hl.dsp.window.close())
-- Super tapped on its own: every app
run(m .. " + SUPER_L", "heap-apps", { release = true })
hl.bind(m .. " + mouse:272", hl.dsp.window.drag(), { mouse = true })
hl.bind(m .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })
run("XF86AudioRaiseVolume", "swayosd-client --output-volume raise", { locked = true, repeating = true })
run("XF86AudioLowerVolume", "swayosd-client --output-volume lower", { locked = true, repeating = true })
run("XF86AudioMute", "swayosd-client --output-volume mute-toggle", { locked = true })
run("XF86MonBrightnessUp", "swayosd-client --brightness raise", { locked = true, repeating = true })
run("XF86MonBrightnessDown", "swayosd-client --brightness lower", { locked = true, repeating = true })
run("XF86KbdBrightnessUp", "brightnessctl -d '*kbd_backlight' set 10%+", { locked = true, repeating = true })
run("XF86KbdBrightnessDown", "brightnessctl -d '*kbd_backlight' set 10%-", { locked = true, repeating = true })
run("XF86LaunchA", "heap-apps") -- F3 on a Mac keyboard
run("XF86LaunchB", "heap-apps") -- F4
run("XF86Eject", "eject -T", { locked = true })
run("XF86AudioPlay", "playerctl play-pause", { locked = true })
run("XF86AudioNext", "playerctl next", { locked = true })
run("XF86AudioPrev", "playerctl previous", { locked = true })

pcall(dofile, home .. "/.config/heap/hyprland.lua")
