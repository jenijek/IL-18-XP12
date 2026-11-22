--[[

  File: main.lua
  -----
  Il-18 (X-Plane 12, SASL3) -- plugin entry point.
  Architecture is the An-24RV-CE one (see CLAUDE.md): logic modules compute,
  3D/2D modules render, modules talk only through il-18/... datarefs.

--]]

-- Project settings
-- 3D panel texture: 2048x2048. Layout inherited from the FS9 virtual cockpit:
--   x    0..1023, y 1024..2047  <- FS $_gau1 (captain + centre panel gauges)
--   x 1024..2047, y 1024..2047  <- FS $_gau2
--   x    0..1023, y    0..1023  <- FS $_gau3
--   x 1024..2047, y    0..1023  <- free (tablet / new instruments)
-- Gauge positions converted from panel.cfg are listed in docs/gauges_panel_map.csv.
size          = {2048, 2048}
panelWidth3d  = 2048
panelHeight3d = 2048
panel2d       = false
project       = "il-18"
pfx           = project.."/"

-- Aircraft root directory (strip plugins/il-18/... suffix from moduleDirectory)
aircraftDirectory = (moduleDirectory:match("^(.+)[/\\]plugins[/\\]il%-18") or moduleDirectory):gsub("[/\\]$","")

-- Plugin data directory -- used for .ini preference files (output subfolder)
pluginDataDir = (moduleDirectory:match("^(.+)[/\\]modules") or moduleDirectory):gsub("[/\\]$","")

-- SASL3 render settings
setAircraftPanelRendering(true)
setInteractivity(true)
set3DRendering(true)
setRenderingMode2D(SASL_RENDER_2D_MULTIPASS)
setPanelRenderingMode(SASL_RENDER_PANEL_DEFAULT)

-- ============================================================
-- Search paths
-- ============================================================
addSearchResourcesPath(moduleDirectory)
addSearchResourcesPath(moduleDirectory.."/../components")
addSearchPath(moduleDirectory.."/core")
addSearchPath(moduleDirectory.."/images")
addSearchPath(moduleDirectory.."/fonts")
addSearchPath(moduleDirectory.."/components")
addSearchPath(moduleDirectory.."/panels")

-- By-system folders (role is the file-name suffix: *_logic / *_3d / *_2d / *_anim)
local systems = {
  "electrical", "fuel", "powerplant", "hydraulics", "flight_ctrls", "aero",
  "failures", "fire", "anti_ice", "lights", "autopilot", "navigation", "comms",
  "flight_instr", "airdata", "pneumatics", "warnings", "audio", "cockpit", "debug",
}
for _, s in ipairs(systems) do
  addSearchPath(moduleDirectory.."/systems/"..s)
end

print("Ilyushin Il-18 (Four-engine turboprop) -- SASL3")
print("---------")

-- ============================================================
-- Foundational scripts (order matters: see CLAUDE.md, Hard Rule 4)
-- ============================================================
include "glbl_func.lua"
include "glbl_draw.lua"
include "glbl_cursors.lua"
include "glbl_sounds.lua"
include "glbl_drfs.lua"
include "glbl_controls.lua"
include "panel_logic.lua"

gvar = {
  frame_time = 0,
  bus_dc27v  = 0,
  bus_ac115v = 0,
  bus_ac36v  = 0,
}

-- Floating panels (declared in panels/panel_windows.lua)
panel_windows {}

-- ============================================================
-- Component table == per-frame update order.
-- Logic modules: name {}            (no position)
-- 3D instruments: name { position = {x, y, w, h} }  in 2048x2048 panel space
-- ============================================================
components = {
  -- Stage 1: empty. Systems are added here as they are ported (see ROADMAP.md).
}

function update()
  gvar.frame_time = get(drf_main.frame_time)
  gvar.bus_dc27v  = get(drf_pwr.bus_dc27v)
  gvar.bus_ac115v = get(drf_pwr.bus_ac115v)
  gvar.bus_ac36v  = get(drf_pwr.bus_ac36v)

  updatePanels()
  updateAll(components)
end
