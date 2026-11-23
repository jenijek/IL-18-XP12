--[[

  File: gear_start_logic.lua
  -----
  Gear down at a flight start. In the tests X-Plane began flights (runway start and "10 nm final")
  with the gear retracted: on the runway the aircraft lay on its belly and the propellers struck.
  For the first 5 s after the aircraft is loaded or a new flight / airport is started:
    * on or near the ground (AGL < 5 m, ground speed < 5 m/s): gear handle down, gear set fully
      down at once (sim/aircraft/parts/acf_gear_deploy and flightmodel2 deploy_ratio);
    * on an approach start (airborne, AGL < 1500 m, IAS < 350 km/h): gear handle down only —
      the gear then extends normally (16 s), as a crew would have it on final.
  Ground lock (TO Il-18V book 4, gear control: limit switch 602 on the RIGHT main strut — with the
  strut compressed the retract button has no power): while the right main gear carries weight the
  gear cannot be retracted; a retract request (G key, joystick button or lever) is cancelled.
  The handle is moved with X-Plane's own command (landing_gear_down) and the dataref, so XP12's
  gear_handle_request logic follows. Outside the window nothing is touched.

--]]

local cmd_down = findCommand("sim/flight_controls/landing_gear_down")
local handle   = globalProperty("sim/cockpit2/controls/gear_handle_down")
local deploy   = simArray("sim/flightmodel2/gear/deploy_ratio", 3)
local acf_dep  = simArray("sim/aircraft/parts/acf_gear_deploy", 3)
local y_agl    = globalProperty("sim/flightmodel/position/y_agl")
local gs       = globalProperty("sim/flightmodel/position/groundspeed")
local ias      = globalProperty("sim/flightmodel/position/indicated_airspeed")
local t_flight = globalProperty("sim/time/total_flight_time_sec")
local on_gnd   = simArray("sim/flightmodel2/gear/on_ground", 3)     -- [3] = right main

local WINDOW = 5.0
local t_left = WINDOW
local t_last = 0

local function arm() t_left = WINDOW end

function onAirportLoaded() arm() end
function onPlaneLoaded() arm() end

function update()
    -- a new flight resets X-Plane's flight timer: re-arm (covers starts the callbacks miss)
    local tf = get(t_flight)
    if tf + 1 < t_last then arm() end
    t_last = tf

    -- ground lock: right main strut compressed -> retraction impossible
    if get(on_gnd[3]) > 0.5 and get(handle) < 1 then
        set(handle, 1); commandOnce(cmd_down)
    end

    if t_left <= 0 then return end
    t_left = t_left - math.max(gvar.frame_time, 0)

    local agl = get(y_agl)
    if agl < 5 and get(gs) < 5 then
        if get(handle) < 1 then set(handle, 1); commandOnce(cmd_down) end
        for i = 1, 3 do
            if get(deploy[i]) < 1 then set(acf_dep[i], 1); set(deploy[i], 1) end
        end
    elseif agl < 1500 and get(ias) * 1.852 < 350 then
        if get(handle) < 1 then set(handle, 1); commandOnce(cmd_down) end
    end
end
