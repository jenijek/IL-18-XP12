--[[

  File: prop_logic.lua
  -----
  АВ-68И propeller intermediate stop (промежуточный упор), as prop_logic.lua of the An-24RV-CE (GPLv3):
  X-Plane alone lets the governor take the blades down to the minimum pitch (-11 deg in the acf, the
  reverse / ground range) whenever the power is low — in flight that is a huge drag, the aircraft
  "falls" and the windmilling engines lose speed. The stop holds the blades at the intermediate
  stop angle in flight.

  Angles: X-Plane blade pitch = real angle - 17 deg (same blade/template as the An-24: real 21 deg
  intermediate stop = 4 deg in X-Plane). РЛЭ Ил-18 5.x: an autorotating prop reaches the intermediate
  stop at TAS 410-420 km/h (flight-test target for this angle).

  Stop engaged / removed (РЛЭ: after touchdown, levers 0 deg УПРТ, props are taken off the stop on
  the crew's command): removed automatically on the ground with all УПРТ < 5 deg and IAS < 150 km/h,
  engaged again with any lever above 20 deg or in the air. The switch in the cockpit comes with the
  engine panels (stage D/E).

  Owner of: il-18/prop/stop, il-18/prop/on_stop[4]

--]]

local pitch  = simArray("sim/cockpit2/engine/actuators/prop_pitch_deg", 4)
local mode   = simArray("sim/flightmodel/engine/ENGN_propmode", 4)       -- 0 feather, 1 normal, 2 beta, 3 reverse
local onground = globalProperty("sim/flightmodel/failures/onground_any")
local ias    = globalProperty("sim/flightmodel/position/indicated_airspeed")

local STOP_XP = 21 - 17          -- intermediate stop, X-Plane pitch

function update()
    local gnd = get(onground) == 1
    local v = get(ias) * 1.852
    local maxu, minu = 0, 200
    for i = 1, 4 do
        local u = get(drf_eng.uprt, i)
        maxu = math.max(maxu, u); minu = math.min(minu, u)
    end
    local stop = get(drf_prop.stop)
    if not gnd or maxu > 20 then stop = 1
    elseif gnd and maxu < 5 and v < 150 then stop = 0 end
    set(drf_prop.stop, stop)

    for i = 1, 4 do
        local held = 0
        -- feathered props (mode 0) and reverse selected on the ground are left alone
        if stop == 1 and get(mode[i]) == 1 and get(pitch[i]) < STOP_XP + 0.05 then
            if get(pitch[i]) < STOP_XP then set(pitch[i], STOP_XP) end
            held = 1
        end
        set(drf_prop.on_stop, held, i)
    end
end
