--[[ ИТЭ-2Т dual tachometer, % of the АИ-20М rotor speed (100 % = 12300 rpm; ground idle 10400 = 84.5 %).
     Dial law measured on the artwork (the FS9 XML table is approximate). ]]
defineProperty("eng", 1)
defineProperty("gauge", "an12!ite12")
local n = get(eng)
local rpm = simArray("sim/cockpit2/engine/indicators/engine_speed_rpm", 4)
local T = {{0, 45}, {20, 107}, {40, 170}, {60, 228}, {80, 297}, {100, 360}, {110, 390}}
local a1, a2 = 45, 45
function update()
    -- tachogenerator-driven: reads without aircraft power
    a1 = lut(T, get(rpm[n]) / 123)
    a2 = lut(T, get(rpm[n + 1]) / 123)
end
-- needle 3 (ite_n1 / ite_n3) = first engine of the pair, needle 2 (ite_n2 / ite_n4) = second
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = get(gauge),
        drivers = { [1] = {show = false},
                    [3] = {angle = function() return a1 end},
                    [2] = {angle = function() return a2 end} } },
}
