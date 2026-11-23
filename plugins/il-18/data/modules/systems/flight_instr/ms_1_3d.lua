--[[ Mach indicator, M 0.5..1.0 (STT artwork MACH_Indicator); fixed index at M 0.7. ]]
local mach = globalProperty("sim/flightmodel/misc/machno")
local M = {{0.4, 147}, {0.5, 204}, {0.6, 261}, {0.7, 318}, {0.8, 385}, {0.9, 456}, {1.0, 513}}
local a = 147
function update() a = lut(M, get(mach)) end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = "stt_il18_v2_1!MACH_Indicator",
        drivers = { [4208] = {angle = function() return a end},
                    [4213] = {angle = lut(M, 0.7)} } },
}
