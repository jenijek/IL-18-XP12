--[[ ЭМИ-3Р three-pointer engine indicator (one per engine).
     Top: fuel pressure 0..100 kgf/cm2; left: oil pressure 0..10 kgf/cm2; right: oil temperature -50..150 C. ]]
defineProperty("eng", 1)
local n = get(eng)
local FP = {{0, -134}, {20, -80}, {40, -31}, {60, 28}, {80, 80}, {100, 131}}
local OP = {{0, 150}, {5, 104}, {10, 41}}
local OT = {{-50, 201}, {0, 228}, {50, 254}, {100, 286}, {150, 324}}
local af, ao, at = -134, 150, 228
function update()
    local on = gvar.bus_ac36v > 20                      -- ЭМИ-3Р are 36 V AC ratiometers
    af = lut(FP, on and get(drf_eng.fuel_press, n) or 0)
    ao = lut(OP, on and get(drf_eng.oil_press, n) or 0)
    at = lut(OT, on and get(drf_eng.oil_temp, n) or -50)
end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = "stt_il18_v2_1!EMI_3R_Eng" .. n,
        drivers = { [4773] = {angle = function() return af end},
                    ["4752@53"] = {angle = function() return ao end},
                    ["4752@159"] = {angle = function() return at end} } },
}
