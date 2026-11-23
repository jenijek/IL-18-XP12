--[[ Flap position indicator, 0..45 deg (measured on the dial: 15 -> 53, 30 -> 115, 45 -> 180). ]]
local flap = simArray("sim/flightmodel2/wing/flap1_deg", 8)
local F = {{0, 0}, {15, 53}, {30, 115}, {45, 180}}
local a = 0
function update()
    local f = 0
    for i = 1, 8 do f = math.max(f, get(flap[i])) end
    a = (gvar.bus_dc27v > 18) and lut(F, f) or 0
end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = "stt_il18_v2_1!FlapsInd",
        drivers = { [22800] = {angle = function() return a end} } },
}
