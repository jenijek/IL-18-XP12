--[[ АГД-1 attitude indicator (STT artwork ATT_AGD_1).
     Aircraft silhouette rotates with roll; pitch scale and sky/ground card move 4 FS px per degree.
     Slip ball at the bottom swings about a centre 405 px above it. ]]
defineProperty("side", 0)
local pitch = {[0] = globalProperty("sim/cockpit2/gauges/indicators/pitch_AHARS_deg_pilot"),
               globalProperty("sim/cockpit2/gauges/indicators/pitch_AHARS_deg_copilot")}
local roll  = {[0] = globalProperty("sim/cockpit2/gauges/indicators/roll_AHARS_deg_pilot"),
               globalProperty("sim/cockpit2/gauges/indicators/roll_AHARS_deg_copilot")}
local slip = globalProperty("sim/cockpit2/gauges/indicators/slip_deg")
local a_roll, dy_card, dy_scale, a_ball = 90, -125, -320, 90
local WIN = {52, 53, 210, 210}
function update()
    local s = get(side)
    local p = get(pitch[s])
    a_roll = 90 + get(roll[s])
    dy_card = -125 + 4 * math.clamp(-30, p, 32)
    dy_scale = -320 + 4 * math.clamp(-80, p, 80)
    a_ball = 90 - math.clamp(-5, get(slip) * 0.3, 5)
end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = "stt_il18_v2_1!ATT_AGD_1",
        drivers = { [24597] = {dy = function() return dy_card end, clip = WIN},
                    [24613] = {dy = function() return dy_scale end, clip = WIN},
                    [24629] = {angle = function() return a_roll end},
                    [24581] = {angle = function() return a_ball end} } },
}
