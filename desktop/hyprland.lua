-- CACHE desktop: floating windows that open maximized, accent colour, light effects.
-- Your own additions go in ~/.config/cache/hyprland.lua (loaded last).
local home = os.getenv("HOME") or ""

local function read(path, fallback)
  local f = io.open(path)
  if not f then return fallback end
  local line = f:read("l")
  f:close()
  if line == nil or line == "" then return fallback end
  return line
end

-- written by cache-theme: return { accent = "rgba(7ddb3bff)", background = "#101312" }
local ok, colors = pcall(dofile, home .. "/.config/cache/hypr-colors.lua")
if not ok or type(colors) ~= "table" then colors = {} end
local accent = colors.accent or "rgba(7ddb3bff)"

hl.monitor({ output = "", mode = "preferred", position = "auto", scale = "auto" })

hl.env("XCURSOR_THEME", "Adwaita")
hl.env("XCURSOR_SIZE", "24")

-- the USB stick: the installer opens by itself, nothing locks, no first-boot guide
local live = io.open("/etc/cache-live", "r")
if live then live:close() end

hl.on("hyprland.start", function()
  for _, c in ipairs({
    "cache-theme apply --startup",
    "waybar",
    "mako",
    "swayosd-server",
    "nm-applet --indicator",
    "udiskie --tray",
    "wl-paste --watch cliphist store",
    "nwg-dock-hyprland -p bottom -i 44 -mb 8 -x -c cache-launcher",
  }) do
    hl.exec_cmd("uwsm app -- " .. c)
  end
  hl.exec_cmd("systemctl --user start hyprpolkitagent.service")
  hl.exec_cmd("xdg-user-dirs-update")
  if live then
    hl.exec_cmd("uwsm app -- cache-installer")
  else
    hl.exec_cmd("uwsm app -- hypridle -c /etc/xdg/hypr/hypridle.conf")
    hl.exec_cmd("uwsm app -- cache-welcome --if-first-run")
  end
end)

hl.config({
  general = {
    gaps_in = 4, gaps_out = 8, border_size = 1,
    col = { active_border = accent, inactive_border = "rgba(3a3f3cff)" },
  },
  decoration = { rounding = 10, blur = { enabled = true, size = 3, passes = 1 }, shadow = { enabled = false } },
  animations = { enabled = true },
  input = { kb_layout = read("/etc/cache-keyboard", "us"), follow_mouse = 1, touchpad = { natural_scroll = true } },
  misc = { disable_hyprland_logo = true, force_default_wallpaper = 0 },
})

hl.window_rule({ name = "float-all", match = { class = ".*" }, float = true })
hl.window_rule({ name = "open-maximized", match = { class = ".*", modal = false }, maximize = true })

hl.gesture({ fingers = 3, direction = "horizontal", action = "workspace" })

local m = "SUPER"
local function run(keys, cmd, opts) hl.bind(keys, hl.dsp.exec_cmd(cmd), opts) end
run(m .. " + SPACE", "cache-launcher")
run(m .. " + A", "cache-launcher")
run(m .. " + T", "uwsm app -- ptyxis")
run(m .. " + E", "uwsm app -- nautilus")
run(m .. " + S", "uwsm app -- cache-store")
run(m .. " + comma", "uwsm app -- cache-settings")
run(m .. " + L", "hyprlock -c /etc/xdg/hypr/hyprlock.conf")
run(m .. " + Escape", "cache-power")
run(m .. " + SHIFT + V", "cache-clipboard")
run("Print", "cache-screenshot")
run(m .. " + SHIFT + S", "cache-screenshot area")
hl.bind(m .. " + Q", hl.dsp.window.close())
hl.bind(m .. " + F", hl.dsp.window.fullscreen())
hl.bind(m .. " + V", hl.dsp.window.float({ action = "toggle" }))
hl.bind(m .. " + TAB", hl.dsp.window.cycle_next())
for i = 1, 9 do
  hl.bind(m .. " + " .. i, hl.dsp.focus({ workspace = i }))
  hl.bind(m .. " + SHIFT + " .. i, hl.dsp.window.move({ workspace = i }))
end
hl.bind(m .. " + mouse:272", hl.dsp.window.drag(), { mouse = true })
hl.bind(m .. " + mouse:273", hl.dsp.window.resize(), { mouse = true })
run("XF86AudioRaiseVolume", "swayosd-client --output-volume raise", { locked = true, repeating = true })
run("XF86AudioLowerVolume", "swayosd-client --output-volume lower", { locked = true, repeating = true })
run("XF86AudioMute", "swayosd-client --output-volume mute-toggle", { locked = true })
run("XF86MonBrightnessUp", "swayosd-client --brightness raise", { locked = true, repeating = true })
run("XF86MonBrightnessDown", "swayosd-client --brightness lower", { locked = true, repeating = true })
run("XF86AudioPlay", "playerctl play-pause", { locked = true })
run("XF86AudioNext", "playerctl next", { locked = true })
run("XF86AudioPrev", "playerctl previous", { locked = true })

pcall(dofile, home .. "/.config/cache/hyprland.lua")
