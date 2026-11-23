--[[ ИКМ torque-meter indicator 2И-100, two engines per dial, 0..100 kgf/cm2 (75..85 at take-off). ]]
defineProperty("eng", 1)
defineProperty("gauge", "stt_il18_v2_1!IKM_Ind_12")
local n = get(eng)
local K = {{0, 148}, {50, 90}, {100, 15}}
local a1, a2 = 148, -148
function update()
    a1 = lut(K, get(drf_eng.ikm, n))
    a2 = -lut(K, get(drf_eng.ikm, n + 1))
end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = get(gauge),
        drivers = { ["22752@30"] = {angle = function() return a1 end},
                    ["22752@133"] = {angle = function() return a2 end} } },
}
