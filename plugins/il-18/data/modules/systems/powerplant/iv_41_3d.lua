--[[ ИВ-41 engine vibration indicator (FS9 XML artwork il-38!evN). Scale law: the XML <Nonlinearity>.
     Running engine reads a steady low vibration (~10 % of scale) until the vibration model (stage E). ]]
defineProperty("eng", 1)
local n = get(eng)
local running = simArray("sim/flightmodel/engine/ENGN_running", 4)
local rpm = simArray("sim/cockpit2/engine/indicators/engine_speed_rpm", 4)
local v = 0
function update()
    local pwr = gvar.bus_ac36v > 20
    v = (pwr and get(running[n]) > 0.5) and math.clamp(0, 10 * get(rpm[n]) / 12300, 12) or 0
end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = "il-38!ev" .. n,
        drivers = { [1] = {value = function() return v end} } },
}
