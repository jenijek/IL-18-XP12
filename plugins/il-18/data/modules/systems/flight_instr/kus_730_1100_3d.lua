--[[ КУС-730/1100 combined airspeed indicator (STT artwork KUS_700_1100).
     Long narrow needle: indicated airspeed 50..730 km/h (outer scale, x100).
     Short needle: true airspeed 400..1100 km/h (inner scale), rests on 400 below it.
     Scale laws measured on the dial artwork. ]]
defineProperty("side", 0)   -- 0 captain, 1 first officer
local ias = {[0] = globalProperty("sim/cockpit2/gauges/indicators/airspeed_kts_pilot"),
             globalProperty("sim/cockpit2/gauges/indicators/airspeed_kts_copilot")}
local tas = globalProperty("sim/flightmodel/position/true_airspeed")
local IAS = {{0, 0}, {50, 3}, {100, 22}, {200, 80}, {300, 135}, {400, 180}, {500, 228}, {600, 273}, {700, 320}, {730, 333}}
local a_ias, a_tas = 0, 201
function update()
    a_ias = lut(IAS, get(ias[get(side)]) * 1.852)
    a_tas = 201 + (math.clamp(400, get(tas) * 3.6, 1100) - 400) * 0.46
end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = "stt_il62_n_v1_03!KUS_700_1100",
        drivers = { [4384] = {angle = function() return a_ias end},
                    [4368] = {angle = function() return a_tas end} } },
}
