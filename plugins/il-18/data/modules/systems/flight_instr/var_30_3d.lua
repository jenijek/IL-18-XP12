--[[ ВАР-30 vertical speed indicator, +-30 m/s, non-linear scale (measured on the dial). ]]
defineProperty("side", 0)
defineProperty("gauge", "stt_baro_2_v1_0!VAR_30")
local vvi = {[0] = globalProperty("sim/cockpit2/gauges/indicators/vvi_fpm_pilot"),
             globalProperty("sim/cockpit2/gauges/indicators/vvi_fpm_copilot")}
local VS = {{0, 0}, {5, 40}, {10, 83}, {20, 135}, {30, 180}}
local a = -90
function update()
    local v = get(vvi[get(side)]) * 0.00508
    local d = lut(VS, math.abs(v))
    a = (v >= 0) and (-90 + d) or (-90 - d)
end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = get(gauge),
        drivers = { [4752] = {angle = function() return a end} } },
}
