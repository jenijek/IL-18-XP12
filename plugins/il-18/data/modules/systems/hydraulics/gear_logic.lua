--[[

  File: gear_logic.lua
  -----
  Landing gear: X-Plane's own gear (since 2026-11-23).

  The Tu-154-style ownership of sim/aircraft/parts/acf_gear_deploy (plugin writes the gear position every
  frame) put the gear up for the first seconds of a runway start - the aircraft fell on its belly and
  caught fire. X-Plane's own gear does not do that (acf: _gear_retract_protect 1 - no retraction on the
  ground, _cyc_time 16 s), so the gear position is X-Plane's again and this module only:
    * on an in-flight approach start (airborne, AGL < 1500 m, IAS 150-400 km/h) puts the handle down once,
      with X-Plane's own gear-down command (the gear then extends normally);
    * mirrors the gear state into the Il-18 datarefs for the cockpit:
        il-18/gear/handle  (0 up, 1 down) = X-Plane's gear handle
        il-18/gear/lock[3] (1 = locked in the end position)
  Hydraulic pressure / emergency extension come with the hydraulic system (stage E).

  Owner of: il-18/gear/handle, il-18/gear/lock[3]

--]]

local h_down   = globalProperty("sim/cockpit2/controls/gear_handle_down")
local ratio    = simArray("sim/flightmodel2/gear/deploy_ratio", 3)
local on_gnd   = simArray("sim/flightmodel2/gear/on_ground", 3)
local t_flight = globalProperty("sim/time/total_flight_time_sec")
local y_agl    = globalProperty("sim/flightmodel/position/y_agl")
local ias      = globalProperty("sim/flightmodel/position/indicated_airspeed")
local cmd_down = findCommand("sim/flight_controls/landing_gear_down")

local checked = false
local t_last = 0

local function approach_start()
    local v = get(ias) * 1.852
    for i = 1, 3 do if get(on_gnd[i]) > 0.5 then return end end
    if v > 150 and v < 400 and get(y_agl) < 1500 and get(h_down) < 0.5 then commandOnce(cmd_down) end
end

function onAirportLoaded() checked = false end
function onPlaneLoaded() checked = false end

function update()
    local tf = get(t_flight)
    if tf + 1 < t_last then checked = false end      -- new flight: X-Plane reset its flight timer
    t_last = tf
    if not checked and tf > 1 then                   -- after the first second: position and speed are valid
        approach_start(); checked = true
    end
    set(drf_gear.handle, get(h_down) > 0.5 and 1 or 0)
    for i = 1, 3 do
        local r = get(ratio[i])
        set(drf_gear.lock, (r <= 0.001 or r >= 0.999) and 1 or 0, i)
    end
end
