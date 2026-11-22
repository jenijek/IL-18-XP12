--[[

  File: panel_windows.lua
  -----
  All floating popups, declared in ONE table and built by one loop
  (template taken from the An-24RV-CE project).

  Entry format:
    { key = "fuel",            -- MUST match a key in drf_panels (core/panel_logic.lua)
      name = "fuel_panel",     -- contextWindow name; saveState persists under it
      position = {60, 100, 512, 725},
      command  = 1,            -- becomes the bindable command Il-18/Panels/panel_1
      description = "Toggle Il-18 fuel panel",
      proportional = true, saveState = true,
      children = function() return { fuel_panel_2d { position = {0, 0, 512, 725} } } end }

  Notes:
    - children is a FUNCTION (lazy component resolution).
    - SASL3/XP12 windows cannot be smaller than 100x100.

--]]

local windows = {
}

for _, w in ipairs(windows) do
    cw_panels[w.key] = contextWindow {
        name = w.name,
        position = w.position,
        noMove = w.noMove,
        noResize = w.noResize,
        noDecore = w.noDecore,
        noBackground = w.noBackground,
        proportional = w.proportional,
        saveState = w.saveState,
        layer = SASL_CW_LAYER_FLOATING_WINDOWS,
        command = w.command and ("Il-18/Panels/panel_" .. w.command) or nil,
        description = w.description,
        visible = w.visible or false,
        components = w.children()
    }
end
