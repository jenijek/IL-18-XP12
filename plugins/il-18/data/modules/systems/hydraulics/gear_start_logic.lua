--[[

  File: gear_start_logic.lua
  -----
  Gear down on the ground at load. When a flight starts on the ground (aircraft load, or a new
  airport / ramp start) X-Plane can come up with the gear handle and gear retracted — then the
  aircraft lies on its belly and the propellers strike. For the first 3 s after the start, if the
  aircraft is on or near the ground and not moving, the gear handle is set down and the gear is
  put fully down (locked). In the air nothing is touched.
  Owner of no il-18/ dataref; writes X-Plane gear handle / deploy ratio only during that window.

--]]

local handle = globalProperty("sim/cockpit2/controls/gear_handle_down")
local deploy = simArray("sim/flightmodel2/gear/deploy_ratio", 3)
local y_agl  = globalProperty("sim/flightmodel/position/y_agl")
local gs     = globalProperty("sim/flightmodel/position/groundspeed")

local WINDOW = 3.0
local t_left = WINDOW

local function arm() t_left = WINDOW end

function onAirportLoaded() arm() end
function onPlaneLoaded() arm() end

function update()
    if t_left <= 0 then return end
    t_left = t_left - gvar.frame_time
    if get(y_agl) < 5 and get(gs) < 5 then
        if get(handle) < 1 then set(handle, 1) end
        for i = 1, 3 do
            if get(deploy[i]) < 1 then set(deploy[i], 1) end
        end
    end
end
