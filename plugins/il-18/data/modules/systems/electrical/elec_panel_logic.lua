--[[

  File: elec_panel_logic.lua
  -----
  Electrical power panel (rear right panel): switches -> X-Plane electrics, indications for the 3D panel.
  Until the Il-18 DC system is ported (stage E: 8 x СТГ-12ТМ, 4 x 12САМ-55, ТГ-16 / ГС-24А, ground power)
  the switches drive the X-Plane default electrical model:
    gen_N_on            -> sim/cockpit2/electrical/generator_on[N-1]
    bat_cap + bat_on    -> sim/cockpit2/electrical/battery_on[0]   (battery feeds the bus only with БОРТ/АЭРОДРОМ)
    source_sel АЭРОДРОМ -> sim/cockpit/electrical/gpu_on
  The sim is written only when a switch MOVES, and a change made in the sim (keyboard commands, situation load)
  is copied back onto the switches, so X-Plane's own start states (cold and dark / engines running) are kept.
  Indications:
    generator ammeters  generator_amps[N-1]
    lamps               «генератор не работает»: bus powered, generator not feeding (switch off or engine stopped)
    voltmeter           by the selector: АКК battery volts, ГС-24А APU generator, РОЗЕТ. ground power,
                        I..IV generator N (excited and turning), ШИНА ЗАПУСКА bus volts
    battery ammeter     battery_amps[0] (load, A)
  Needles as on the An-24 (electric_panel_logic.lua): inertia NEEDLE_SPEED 6 /s, and while a generator turns its
  ammeter needle trembles slightly from the commutator ripple (about 0.3 deg); the battery ammeter trembles while
  any generator turns. Voltmeter: inertia only.

--]]

local gen_on_x  = simArray("sim/cockpit2/electrical/generator_on", 4)
local gen_amp_x = simArray("sim/cockpit2/electrical/generator_amps", 4)
local running   = simArray("sim/flightmodel/engine/ENGN_running", 4)
local bat_on_x  = globalProperty("sim/cockpit2/electrical/battery_on[0]")
local bat_amp_x = globalProperty("sim/cockpit2/electrical/battery_amps[0]")
local bat_v_x   = globalProperty("sim/cockpit2/electrical/battery_voltage_actual_volts[0]")
local bus_v_x   = globalProperty("sim/cockpit2/electrical/bus_volts[0]")
local gpu_x     = globalProperty("sim/cockpit/electrical/gpu_on")
local apu_run   = globalProperty("sim/cockpit2/electrical/APU_running")
local apu_gen   = globalProperty("sim/cockpit2/electrical/APU_generator_on")

local GEN_V = 28.5          -- ГСР regulated voltage, V
local NEEDLE_SPEED = 6.0    -- An-24 needle inertia: k = 6 * dt per frame
local GEN_RIPPLE = 1.4      -- A, generator ammeter tremble span (0.44 deg/A on the 0..500 A dial -> ~0.3 deg)
local BAT_RIPPLE = 1.0      -- A, battery ammeter (0.5 deg/A)

local e = drf_elec
local last = nil            -- switch and sim values seen on the previous frame
local needle = {gen = {0, 0, 0, 0}, volt = 0, bat = 0}

local function bat_feeds()
    return get(e.bat_cap) == 1 and get(e.bat_on) == 1 and get(e.source_sel) ~= 0
end

local function snapshot()
    local s = {gen = {}, gen_x = {}}
    for i = 1, 4 do s.gen[i] = get(e.gen_on[i]); s.gen_x[i] = get(gen_on_x[i]) end
    s.bat_cap, s.bat_on, s.src = get(e.bat_cap), get(e.bat_on), get(e.source_sel)
    s.bat_x, s.gpu_x = get(bat_on_x), get(gpu_x)
    return s
end

-- switches follow the sim (first frame, situation load, sim-side commands)
local function adopt_battery(on)
    if on then
        set(e.bat_cap, 1); set(e.bat_on, 1)
        if get(e.source_sel) == 0 then set(e.source_sel, 1) end
    else
        set(e.bat_on, 0)
    end
end

local function sync_from_sim()
    for i = 1, 4 do set(e.gen_on[i], get(gen_on_x[i]) ~= 0 and 1 or 0) end
    local bat, gpu = get(bat_on_x) ~= 0, get(gpu_x) ~= 0
    if gpu then set(e.source_sel, 2) elseif not bat then set(e.source_sel, 0) end
    adopt_battery(bat)
    if not bat then set(e.bat_cap, 0) end
end

function onAirportLoaded() last = nil end
function onPlaneLoaded() last = nil end

local function lag(cur, target, dt)
    return cur + (target - cur) * math.min(1, NEEDLE_SPEED * dt)
end

function update()
    local dt = gvar.frame_time
    if last == nil then
        sync_from_sim()
        last = snapshot()
    end
    local now = snapshot()

    -- sim changed by itself since the last frame (keyboard command, situation load) -> switches,
    -- unless the switch was moved in this same frame (then the switch wins below)
    for i = 1, 4 do
        if now.gen_x[i] ~= last.gen_x[i] and now.gen[i] == last.gen[i] then
            set(e.gen_on[i], now.gen_x[i] ~= 0 and 1 or 0); now.gen[i] = last.gen[i]
        end
    end
    local bat_moved = now.bat_cap ~= last.bat_cap or now.bat_on ~= last.bat_on or now.src ~= last.src
    if now.bat_x ~= last.bat_x and not bat_moved then adopt_battery(now.bat_x ~= 0) end
    -- ground power plugged in from the sim (ground services menu) -> АЭРОДРОМ; when the sim drops it (no GPU in
    -- flight) the switch stays where the crew put it, the voltmeter shows the socket dead
    if now.gpu_x ~= 0 and last.gpu_x == 0 and now.src == last.src then set(e.source_sel, 2) end

    -- switch moved -> sim
    for i = 1, 4 do
        if now.gen[i] ~= last.gen[i] then set(gen_on_x[i], now.gen[i]) end
    end
    if bat_moved then set(bat_on_x, bat_feeds() and 1 or 0) end
    if now.src ~= last.src then set(gpu_x, now.src == 2 and 1 or 0) end
    last = snapshot()

    -- indications
    if dt <= 0 then return end
    local bus_v = get(bus_v_x)
    local any_turning = false
    for i = 1, 4 do
        local turning = get(running[i]) ~= 0
        local feeding = get(e.gen_on[i]) == 1 and turning
        any_turning = any_turning or turning
        needle.gen[i] = lag(needle.gen[i], feeding and math.max(0, get(gen_amp_x[i])) or 0, dt)
        if feeding then needle.gen[i] = needle.gen[i] + (math.random() - 0.5) * GEN_RIPPLE end
        set(e.ind_gen_amp, needle.gen[i], i)
        set(e.ind_gen_lamp, (bus_v > 18 and not feeding) and 1 or 0, i)
    end

    local sel, v = get(e.volt_sel), 0
    if sel == 0 then v = get(bat_v_x)
    elseif sel == 1 then v = (get(apu_run) ~= 0 and get(apu_gen) ~= 0) and GEN_V or 0
    elseif sel == 2 then v = get(gpu_x) ~= 0 and GEN_V or 0
    elseif sel >= 3 and sel <= 7 and sel ~= 5 then
        local n = (sel <= 4) and (sel - 2) or (sel - 3)      -- 3,4 -> I,II   6,7 -> III,IV
        v = (get(e.gen_on[n]) == 1 and get(running[n]) ~= 0) and GEN_V or 0
    elseif sel == 8 then v = bus_v
    end
    needle.volt = lag(needle.volt, v, dt)
    set(e.ind_volt, needle.volt)

    needle.bat = lag(needle.bat, math.abs(get(bat_amp_x)), dt)
    if any_turning and get(bat_on_x) ~= 0 then needle.bat = needle.bat + (math.random() - 0.5) * BAT_RIPPLE end
    set(e.ind_bat_amp, needle.bat)
end
