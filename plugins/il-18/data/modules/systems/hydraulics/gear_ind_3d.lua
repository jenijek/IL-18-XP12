--[[ Gear position signalling: green = down and locked, red = up and locked, dark = in transit.
     «ВЫПУСТИ ШАССИ»: gear not down with the levers retarded (УПРТ < 30) in flight.
     «ВЫПУСТИ ЗАКРЫЛКИ»: gear down, flaps up, in flight. ]]
local deploy = simArray("sim/flightmodel2/gear/deploy_ratio", 3)
local onground = globalProperty("sim/flightmodel/failures/onground_any")
local flap = simArray("sim/flightmodel2/wing/flap1_deg", 8)
local up, dn = {false, false, false}, {false, false, false}
local warn_gear, warn_flap = false, false
function update()
    local pwr = gvar.bus_dc27v > 18
    local all_dn = true
    for i = 1, 3 do
        local r = get(deploy[i])
        dn[i] = pwr and r > 0.999
        up[i] = pwr and r < 0.001
        all_dn = all_dn and r > 0.999
    end
    local air = get(onground) == 0
    local low = 200
    for i = 1, 4 do low = math.min(low, get(drf_eng.uprt, i)) end
    local f = 0
    for i = 1, 8 do f = math.max(f, get(flap[i])) end
    warn_gear = pwr and air and not all_dn and low < 30
    warn_flap = pwr and air and all_dn and f < 5
end
local function on(t, i) return function() return t[i] end end
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = "stt_il18_v2_1!GearInd",
        drivers = { ["4837@59"] = {show = on(dn, 2)}, ["4837@85"] = {show = on(dn, 1)}, ["4837@112"] = {show = on(dn, 3)},
                    ["4853@56"] = {show = on(up, 2)}, ["4848@85"] = {show = on(up, 1)}, ["4853@109"] = {show = on(up, 3)},
                    [4816] = {show = function() return warn_gear end},
                    [4821] = {show = function() return warn_flap end},
                    [4832] = {show = false} } },
}
