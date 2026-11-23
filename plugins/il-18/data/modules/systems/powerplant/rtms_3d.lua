--[[ РТМС fuel flowmeter: needle = flow 0..1200 kg/h, drums = fuel remaining for the engine, x10 kg. ]]
defineProperty("eng", 1)
local n = get(eng)
local a = -155
local d = {0, 0, 0}
local DIG = 25                  -- drum pitch, FS px per digit (strip 0..9,0; digit 0 shows at rest)
local function drum_dy(v) return -v * DIG end
function update()
    a = -155 + 25.4 * math.clamp(0, get(drf_eng.fuel_flow, n) / 100, 12)
    local c = math.floor(get(drf_eng.fuel_left, n) / 10 + 0.5) % 1000
    d[1], d[2], d[3] = math.floor(c / 100), math.floor(c / 10) % 10, c % 10
end
local function drv(i, x)
    return {dy = function() return drum_dy(d[i]) end, clip = {x, 154, 28, 25}}
end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = "stt_il18_v2_1!RTMS_" .. n,
        drivers = { [4709] = {angle = function() return a end},
                    [4704] = drv(1, 83), [4693] = drv(2, 111), [4688] = drv(3, 139) } },
}
