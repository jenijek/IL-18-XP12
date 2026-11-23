--[[

  File: gear_logic.lua
  -----
  Landing gear position, owned by the plugin as on the Tu-154M-CE (landing_gears.lua, GPLv3, LincolnCFCruz):
  the module writes sim/aircraft/parts/acf_gear_deploy every frame, so X-Plane never moves the gear by
  itself (it can no longer start a flight with the gear up and drop the aircraft on its belly).

    * flight start (first 5 s of X-Plane's flight timer, or after a plane / airport load):
        default (on the ground, on approach, AGL < 1500 m and IAS < 400 km/h, or not yet known)
                             -> gear DOWN and locked at once, handle down
        flying (IAS > 150 km/h) and high / fast -> gear up and locked, handle up
      (until 2026-11-23 an approach start had the gear extending for 16 s and a ground start could
       spend the first frames with the gear up -> the aircraft dropped and caught fire)
    * a leg standing on the ground with the handle down is always fully down (no belly drop).
    * handle: X-Plane commands landing_gear_up / _down / _toggle (G key, joystick) are taken over and
      only set il-18/gear/handle (0 up, 1 down); X-Plane's handle datarefs follow it.
    * ground lock (TO Il-18V book 4, gear control): with the RIGHT main strut compressed, limit switch 602
      leaves the retract button without power -> no retraction while that leg carries weight.
    * travel: 16 s each way (acf _cyc_time); the gear moves only with 27 V on the control circuit.
      Hydraulic pressure / emergency extension come with the hydraulic system (stage E).

  Owner of: il-18/gear/handle, il-18/gear/lock[3] (1 = locked in the end position)

--]]

local deploy   = simArray("sim/aircraft/parts/acf_gear_deploy", 3)
local h_down   = globalProperty("sim/cockpit2/controls/gear_handle_down")
local h_status = globalProperty("sim/cockpit/switches/gear_handle_status")
local on_gnd   = simArray("sim/flightmodel2/gear/on_ground", 3)        -- [3] = right main
local t_flight = globalProperty("sim/time/total_flight_time_sec")
local y_agl    = globalProperty("sim/flightmodel/position/y_agl")
local ias      = globalProperty("sim/flightmodel/position/indicated_airspeed")

local CYCLE = 16.0          -- s, full travel
local pos = {1, 1, 1}                       -- gear down from the very first frame
for i = 1, 3 do set(deploy[i], 1) end
local started = false
local t_last = 0

local function handle() return get(drf_gear.handle) end
local function set_handle(v)
    set(drf_gear.handle, v)
    set(h_down, v); set(h_status, v)
end

local function ground_locked() return get(on_gnd[3]) > 0.5 end

local function cmd_up(phase)
    if phase == 0 and not ground_locked() then set_handle(0) end
    return 0
end
local function cmd_down(phase)
    if phase == 0 then set_handle(1) end
    return 0
end
local function cmd_toggle(phase)
    if phase == 0 then
        if handle() == 1 then cmd_up(0) else set_handle(1) end
    end
    return 0
end
registerCommandHandler(findCommand("sim/flight_controls/landing_gear_up"), 0, cmd_up)
registerCommandHandler(findCommand("sim/flight_controls/landing_gear_down"), 0, cmd_down)
registerCommandHandler(findCommand("sim/flight_controls/landing_gear_toggle"), 0, cmd_toggle)

-- initial state for a flight start
local function flight_start()
    local agl, v = get(y_agl), get(ias) * 1.852
    -- gear up only for a start that is really flying: while X-Plane loads the scenery y_agl can read
    -- thousands of metres for the first seconds of a runway start (IAS 0) -> that put the gear up and the
    -- aircraft fell on its belly (2026-11-23). IAS > 150 km/h is never true on a ramp / runway start.
    local airborne_high = v > 150 and (agl > 1500 or (agl > 50 and v > 400))
    for i = 1, 3 do if get(on_gnd[i]) > 0.5 then airborne_high = false end end
    if airborne_high then
        pos = {0, 0, 0}; set_handle(0)          -- cruise start: gear up and locked
    else
        pos = {1, 1, 1}; set_handle(1)          -- ground / approach: gear down and locked at once
    end
end

function onAirportLoaded() started = false end
function onPlaneLoaded() started = false end

function update()
    local tf = get(t_flight)
    if tf + 1 < t_last then started = false end   -- new flight: X-Plane reset its flight timer
    t_last = tf
    if not started or tf < 5 then
        flight_start(); started = true
    end

    -- a retract request while the right main strut is compressed is cancelled (switch 602)
    if handle() == 0 and ground_locked() then set_handle(1) end
    -- keep X-Plane's handle on ours (another plugin / hardware switch cannot flip it)
    if get(h_down) ~= handle() then set(h_down, handle()); set(h_status, handle()) end

    local dt = gvar.frame_time
    if dt > 0 and gvar.bus_dc27v > 18 then
        local target = handle()
        for i = 1, 3 do
            local p = pos[i]
            if p < target then p = math.min(target, p + dt / CYCLE)
            elseif p > target then p = math.max(target, p - dt / CYCLE) end
            pos[i] = p
        end
    end
    for i = 1, 3 do
        if handle() == 1 and get(on_gnd[i]) > 0.5 then pos[i] = 1 end   -- a leg carrying weight is down
        set(deploy[i], pos[i])
        set(drf_gear.lock, (pos[i] == 0 or pos[i] == 1) and 1 or 0, i)
    end
end

function onModuleDone()
    for i = 1, 3 do set(deploy[i], 1) end
end
