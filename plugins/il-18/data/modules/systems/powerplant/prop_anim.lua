--[[

  File: prop_anim.lua
  -----
  Propeller parking, after prop_anim.lua of the An-24RV-CE (GPLv3, LincolnCFCruz).

  The 3D blades are the An-24 AV-72 blades scaled to the Il-18 AV-68I (objects/ext_props_an24.obj,
  tools/an24_props.py). X-Plane spins them and swaps them for its prop disc (il-18_prop_disc_4.png,
  the An-24 disc texture) as the RPM rises. When a propeller has stopped, X-Plane leaves it at a
  random angle; here, as on the An-24, the stopped prop is turned slowly (0.5 deg per frame) to the
  nearest parking angle, so it settles like a real one instead of snapping:
    park position 0 = "X" (45, 135, 225, 315 deg), 1 = "+" (0, 90, 180, 270 deg).
  The prop is only parked while it is (almost) not turning, and released as soon as it turns again.

--]]

local PARK_POS = 0                    -- 0 = "X", 1 = "+"
local STOP_RAD = 0.5                  -- rad/s: below this the propeller counts as stopped

local over  = simArray("sim/flightmodel2/engines/prop_disc/override", 4)
local angle = simArray("sim/flightmodel2/engines/prop_rotation_angle_deg", 4)
local speed = simArray("sim/flightmodel2/engines/prop_rotation_speed_rad_sec", 4)

local function parked(a)
    local off = PARK_POS == 0 and 45 or 0
    return (math.floor(a) - off) % 90 == 0
end

local function checkpark(i)
    if math.abs(get(speed[i])) < STOP_RAD then
        local a = get(angle[i])
        if parked(a) then a = math.floor(a) else a = (a + 0.5) % 360 end
        set(over[i], 1)
        set(angle[i], a)
    elseif get(over[i]) ~= 0 then
        set(over[i], 0)
    end
end

for i = 1, 4 do set(over[i], 0) end

function update()
    for i = 1, 4 do checkpark(i) end
end

function onModuleDone()
    for i = 1, 4 do set(over[i], 0) end
end
