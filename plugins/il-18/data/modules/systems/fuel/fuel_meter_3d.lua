--[[ СЭТС wing fuel quantity indicator, 0..10000 kg (outer scale x100 kg). ]]
defineProperty("side", 0)       -- 0 left wing, 1 right wing
local s = get(side)
local a = -152
function update()
    local kg = (s == 0) and get(drf_fuel.left_kg) or get(drf_fuel.right_kg)
    if gvar.bus_ac115v < 90 then kg = 0 end
    a = -152 + 3.05 * math.clamp(0, kg / 100, 100)
end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = (s == 0) and "il18!Fuelmeter_Left" or "il18!Fuelmeter_Right",
        drivers = { [49152] = {angle = function() return a end} } },
}
