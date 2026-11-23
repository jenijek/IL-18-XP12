--[[

  File: elec_panel_3d.lua
  -----
  Electrical power panel, rear right panel of the cockpit (FS9 IL18.gau artwork, every switch position is
  an FS9 frame): 4 generator switches with their «генератор не работает» lamps and ammeters, the guarded
  battery switch, БОРТ - ВЫКЛ - АЭРОДРОМ, the voltmeter selector, voltmeter and battery ammeter.
  Render and clicks only: values come from elec_panel_logic.lua (drf_elec, docs/ELECTRICAL_PANEL.md).
  The FS9 cockpit shows several of these gauges twice (one generator group per pair of СТГ); both copies
  sample the same panel area, so they move together and either one can be clicked.

  Positions: full panel, size in 2048-layout units (docs/gauges_panel_map.csv).
  Clicks:
    generator switch     click: toggle (up = ON)
    battery switch       guard closed: click opens it; open: upper part toggles the switch,
                         lower part (the guard) closes it and pushes the switch OFF
    БОРТ / АЭРОДРОМ      upper half: one step up (АЭРОДРОМ -> ВЫКЛ -> БОРТ), lower half: one step down
    voltmeter selector   left half: one position counter-clockwise, right half: clockwise

--]]

size = {2048, 2048}

local e = drf_elec

local snd_tumbler = loadSample('sounds/custom/tumbler.wav')
local snd_cap     = loadSample('sounds/custom/cap.wav')
local snd_sel     = loadSample('sounds/custom/selector.wav')

-- dial laws, measured on the FS9 artwork (degrees clockwise from 12 o'clock)
local GEN_AMP = {{0, -97}, {100, -52}, {200, -9}, {300, 34}, {400, 77}, {500, 122}}   -- 16640: A x 100, 0..5
local function bat_amp_deg(a) return -90 + 0.5 * math.clamp(-20, a, 420) end          -- 9984: A x 100, 0..4
local function volt_deg(v) return -120 + 8 * math.clamp(0, v, 30) end                 -- 10240: V x 10, 0..3
-- voltmeter selector detents (9216): АКК, ГС-24А, РОЗЕТ., I, II, ВЫКЛ, III, IV, ШИНА ЗАПУСКА
local VSEL_DEG = {[0] = -148, -113, -90, -64, -35, 0, 33, 62, 95}

-- 2048-layout rectangles
local R = {
    tumbler = {{724, 1027, 45, 69}, {777, 1027, 45, 69}, {829, 1027, 45, 69}, {882, 1027, 45, 69}},
    lamp    = {{932, 1076, 18, 18}, {951, 1076, 18, 18}, {970, 1076, 18, 18}, {990, 1076, 18, 18}},
    amp     = {{408, 1026, 66, 68}, {484, 1026, 66, 68}, {560, 1026, 66, 68}, {632, 1026, 66, 68}},
    bort    = {1087, 1808, 97, 70},
    bat     = {1867, 1048, 40, 70},
    vsel    = {1820, 1140, 133, 124},
    a_akk   = {1920, 1041, 75, 75},
    volt    = {1966, 1195, 75, 74},
}

local function step(d, lo, hi, dv)
    local v = get(d) + dv
    if v < lo or v > hi then return false end
    set(d, v)
end

local comps = {}
local function add(c) comps[#comps + 1] = c end

for i = 1, 4 do
    add(fs9_gauge { position = R.amp[i], gauge = "il18!A_Engine" .. i .. "_generator",
        drivers = { [16896] = {angle = function() return lut(GEN_AMP, get(e.ind_gen_amp, i)) end} } })
    add(fs9_gauge { position = R.lamp[i], gauge = "il18!Lamp_eng" .. i .. "_generator",
        drivers = { [17408] = {frame = function() return get(e.ind_gen_lamp, i) end} } })
    add(fs9_gauge { position = R.tumbler[i], gauge = "il18!Tumbler_eng" .. i .. "_generator",
        drivers = { [12800] = {frame = function() return get(e.gen_on[i]) end} } })
    add(toggleSwitch { position = R.tumbler[i], drf = e.gen_on[i], sound = snd_tumbler })
end

-- БОРТ - ВЫКЛ - АЭРОДРОМ (frames: 0 ВЫКЛ, 1 БОРТ, 2 АЭРОДРОМ = source_sel)
local UP_OF   = {[2] = 0, [0] = 1}
local DOWN_OF = {[1] = 0, [0] = 2}
add(fs9_gauge { position = R.bort, gauge = "il18!Bort_bus",
    drivers = { [9728] = {frame = function() return get(e.source_sel) end} } })
do
    local x, y, w, h = R.bort[1], R.bort[2], R.bort[3], R.bort[4]
    add(stepButton { position = {x, y + h / 2, w, h / 2}, cursor = Cursors.UP, sound = snd_tumbler,
        onStep = function() local v = UP_OF[get(e.source_sel)]; if v == nil then return false end; set(e.source_sel, v) end })
    add(stepButton { position = {x, y, w, h / 2}, cursor = Cursors.DOWN, sound = snd_tumbler,
        onStep = function() local v = DOWN_OF[get(e.source_sel)]; if v == nil then return false end; set(e.source_sel, v) end })
end

-- battery switch under a red guard (frames: 0 open/OFF, 1 open/ON, 2 guard closed)
add(fs9_gauge { position = R.bat, gauge = "il18!Accumulator",
    drivers = { [8960] = {frame = function()
        if get(e.bat_cap) == 0 then return 2 end
        return get(e.bat_on)
    end} } })
do
    local x, y, w, h = R.bat[1], R.bat[2], R.bat[3], R.bat[4]
    local function guard_closed() return get(e.bat_cap) == 0 end
    -- upper part: the switch lever (or the closed guard)
    add(clickable { position = {x, y + 30, w, h - 30}, cursor = Cursors.HAND,
        onMouseDown = function()
            if guard_closed() then
                set(e.bat_cap, 1); playUISound(snd_cap)
            else
                set(e.bat_on, 1 - get(e.bat_on)); playUISound(snd_tumbler)
            end
            return true
        end })
    -- lower part: the guard hinge
    add(clickable { position = {x, y, w, 30}, cursor = Cursors.HAND,
        onMouseDown = function()
            if guard_closed() then
                set(e.bat_cap, 1)
            else
                set(e.bat_on, 0); set(e.bat_cap, 0)
            end
            playUISound(snd_cap)
            return true
        end })
end
registerRemoteClick(e.bat_cap, snd_cap)
registerRemoteClick(e.bat_on, snd_tumbler)

-- voltmeter selector, voltmeter, battery ammeter
add(fs9_gauge { position = R.vsel, gauge = "il18!V_selector",
    drivers = { [9472] = {angle = function() return VSEL_DEG[get(e.volt_sel)] or 0 end} } })
do
    local x, y, w, h = R.vsel[1], R.vsel[2], R.vsel[3], R.vsel[4]
    add(stepButton { position = {x, y, w / 2, h}, cursor = Cursors.ROTATE_LEFT, sound = snd_sel,
        onStep = function() return step(e.volt_sel, 0, 8, -1) end })
    add(stepButton { position = {x + w / 2, y, w / 2, h}, cursor = Cursors.ROTATE_RIGHT, sound = snd_sel,
        onStep = function() return step(e.volt_sel, 0, 8, 1) end })
end
add(fs9_gauge { position = R.volt, gauge = "il18!Voltmetr",
    drivers = { [8448] = {angle = function() return volt_deg(get(e.ind_volt)) end} } })
add(fs9_gauge { position = R.a_akk, gauge = "il18!A_akk",
    drivers = { [8448] = {angle = function() return bat_amp_deg(get(e.ind_bat_amp)) end} } })

components = comps
