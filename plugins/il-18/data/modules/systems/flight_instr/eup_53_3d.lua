--[[ ЭУП-53 turn and slip indicator (STT artwork EUP_R).
     Needle: 45 deg bank at 500 km/h (4.05 deg/s) on the 45 marks (+-28 deg of needle travel).
     Ball: in the curved tube, rotated about the tube centre of curvature (R = 105 FS px). ]]
local turn = globalProperty("sim/cockpit2/gauges/indicators/turn_rate_heading_deg_pilot")
local slip = globalProperty("sim/cockpit2/gauges/indicators/slip_deg")
local a_turn, r_ball = 0, 0
function update()
    a_turn = math.clamp(-40, get(turn) * 28 / 4.05, 40)
    r_ball = -math.clamp(-30, get(slip) * 1.5, 30)
end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = "stt_il18_v2_1!EUP_R",
        drivers = { [4640] = {angle = function() return a_turn end},
                    [4592] = {dx = 62, dy = -166, px = 115, py = 40, rot = function() return r_ball end} } },
}
