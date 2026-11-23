--[[ УПРТ-2 fuel-control lever position indicator, two engines per dial (0..100 deg, 2.5 deg of dial per deg). ]]
defineProperty("eng", 1)                         -- first engine of the pair: 1 (dial 1-2) or 3 (dial 3-4)
defineProperty("gauge", "stt_il18_v2_1!UPRT_2_12")
local n1 = get(eng)
local a1, a2 = 215, 215
function update()
    a1 = 215 + 2.5 * get(drf_eng.uprt, n1)
    a2 = 215 + 2.5 * get(drf_eng.uprt, n1 + 1)
end
-- needle bitmaps: 4416 (dial 1-2) / 4432 (dial 3-4) = first engine, 4421 / 4437 = second engine
components = {
    fs9_gauge { position = {0, 0, size[1], size[2]}, gauge = get(gauge),
        drivers = { [4416] = {angle = function() return a1 end}, [4432] = {angle = function() return a1 end},
                    [4421] = {angle = function() return a2 end}, [4437] = {angle = function() return a2 end} } },
}
