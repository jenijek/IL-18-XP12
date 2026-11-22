--[[

  File: panel_logic.lua
  -----
  Floating-window visibility logic (same design as the An-24RV-CE project):
  bidirectional sync between il-18/panels/* datarefs and the contextWindows
  created by panels/panel_windows.lua.
    - dataref changed (menu button, 3D hotspot, close button) -> window follows
    - window changed (Il-18/Panels/panel_N command, decoration close) -> dataref follows
  On the first frame the window state wins and is written back to the dataref.

--]]

-- Panel visibility datarefs (0 = hidden, 1 = visible). Keys MUST match panel_windows.lua.
drf_panels = {
}

-- Context window handles, filled by panels/panel_windows.lua during load.
cw_panels = {}

local last_state = {}

function updatePanels()
    for key, drf in pairs(drf_panels) do
        local win = cw_panels[key]
        if win then
            local drfV = get(drf) ~= 0
            local winV = win:isVisible()
            if last_state[key] == nil then
                if winV ~= drfV then
                    setbool(drf, winV)
                end
                last_state[key] = winV
            elseif drfV ~= last_state[key] then
                if winV ~= drfV then
                    win:setIsVisible(drfV)
                end
                last_state[key] = drfV
            elseif winV ~= drfV then
                setbool(drf, winV)
                last_state[key] = winV
            end
        end
    end
end
