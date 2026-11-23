--[[ РВ-УМ radio altimeter indicator, 0..600 m (non-linear dial, measured on the artwork).
     Second pointer: preset dangerous-altitude index (60 m until the setting knob is wired). ]]
local ra = globalProperty("sim/cockpit2/gauges/indicators/radio_altimeter_height_ft_pilot")
local RV = {{0, -116}, {20, -74}, {40, -41}, {60, -20}, {80, 0}, {100, 22}, {200, 51}, {300, 79}, {400, 100}, {600, 126}}
local a, a_set = -116, lut(RV, 60)
function update()
    local h = get(ra) * 0.3048
    if gvar.bus_dc27v < 18 or h > 650 then h = 0 end          -- no power / out of range: needle on 0
    a = lut(RV, h)
end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = "stt_il18_v2_1!RV_UM",
        drivers = { [22549] = {angle = function() return a end},
                    [22544] = {angle = a_set} } },
}
