--[[ ВД-10 barometric altimeter (STT artwork Altimeter / Altimeter_2).
     Long needle: metres (1000 m per turn), short wide needle: kilometres (10 km per turn).
     Counter window: pressure setting, mm Hg (tape 5 px per mm). The two edge indices show the
     altitude correction of the pressure setting (~11 m per mm Hg from 760), as on the real ВД-10. ]]
defineProperty("side", 0)
defineProperty("gauge", "stt_baro_2_v1_0!Altimeter")
local alt = {[0] = globalProperty("sim/cockpit2/gauges/indicators/altitude_ft_pilot"),
             globalProperty("sim/cockpit2/gauges/indicators/altitude_ft_copilot")}
local baro = {[0] = globalProperty("sim/cockpit2/gauges/actuators/barometer_setting_in_hg_pilot"),
              globalProperty("sim/cockpit2/gauges/actuators/barometer_setting_in_hg_copilot")}
local a_m, a_km, a_im, a_ikm, dy_tape = 0, 0, 0, 0, 0
function update()
    local s = get(side)
    local h = get(alt[s]) * 0.3048
    a_m, a_km = (h % 1000) * 0.36, (h % 10000) * 0.036
    local mm = get(baro[s]) * 25.4
    local dh = (mm - 760) * 11
    a_im, a_ikm = (dh % 1000) * 0.36, (dh % 10000) * 0.036
    dy_tape = 1 - 5 * (math.clamp(710, mm, 815) - 710)
end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = get(gauge),
        drivers = { [4693] = {angle = function() return a_m end},
                    [4688] = {angle = function() return a_km end},
                    [4677] = {angle = function() return a_im end},
                    [4672] = {angle = function() return a_ikm end},
                    [4624] = {show = false},                        -- alternative rotating-disc design
                    [4709] = {dy = function() return dy_tape end, clip = {54, 60, 40, 30}} } },
}
