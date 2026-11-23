--[[

  File: eng_instr_logic.lua
  -----
  Values shown by the АИ-20М engine instruments (УПРТ-2, ЭМИ-3Р, ИКМ, РТМС) and the fuel gauges.
  First-order models calibrated to the РЛЭ (docs/RLE_EXTRACT.md, section powerplant):
    УПРТ   0 deg ground idle .. 100 deg take-off (lever ratio x 105; 84 nominal, 72 = 0.85 nominal)
    oil    pressure 4..5.5 kgf/cm2 (>= 4 at idle), inlet temperature +70..80 C in operation
    fuel   pressure before the injectors <= 65 kgf/cm2 at take-off
    ИКМ    75..85 at take-off power
  Stage E (systems) replaces these with the real oil / fuel / torque-meter systems.

--]]

local thr     = simArray("sim/cockpit2/engine/actuators/throttle_ratio", 4)
local running = simArray("sim/flightmodel/engine/ENGN_running", 4)
local rpm     = simArray("sim/cockpit2/engine/indicators/engine_speed_rpm", 4)
local ff      = simArray("sim/cockpit2/engine/indicators/fuel_flow_kg_sec", 4)
local trq     = simArray("sim/cockpit2/engine/indicators/torque_n_mtr", 4)
local tanks   = simArray("sim/flightmodel/weight/m_fuel", 9)
local oat     = globalPropertyf("sim/cockpit2/temperature/outside_air_temp_degc")

local RPM_NOM  = 12300     -- АИ-20М rotor speed, nominal / take-off
local TRQ_TO   = 28160     -- N*m at the propeller: 3170 kW (4250 hp) at 1075 rpm
local IKM_TO   = 80        -- ИКМ at take-off torque
local FF_TO    = 1020 / 3600   -- take-off fuel flow, kg/s (0.24 kg/hp/h)

local oilT = {}
local started = false

local function lag(cur, target, tau, dt)
    return cur + (target - cur) * math.min(1, dt / tau)
end

function update()
    local dt = gvar.frame_time
    if dt <= 0 then return end
    local t_out = get(oat)
    for i = 1, 4 do
        local on = get(running[i]) > 0.5
        local n = get(rpm[i]) / RPM_NOM
        local tr = get(thr[i])
        set(drf_eng.uprt, math.clamp(0, tr * 105, 105), i)

        -- oil: pressure from rotor speed (5.3 at nominal, ~4.1 at ground idle 10400), cold oil reads high
        oilT[i] = oilT[i] or t_out
        oilT[i] = lag(oilT[i], on and (70 + 10 * tr) or t_out, on and 240 or 900, dt)
        local p_oil = 5.3 * math.max(0, n) ^ 1.5
        if oilT[i] < 30 then p_oil = p_oil * (1 + (30 - oilT[i]) / 100) end
        set(drf_eng.oil_temp, oilT[i], i)
        set(drf_eng.oil_press, lag(get(drf_eng.oil_press, i), p_oil, 0.8, dt), i)

        -- fuel before the injectors: dp ~ flow^2
        local q = get(ff[i])
        local p_f = (n > 0.1) and (8 + 57 * (q / FF_TO) ^ 2) or 0
        set(drf_eng.fuel_press, lag(get(drf_eng.fuel_press, i), math.clamp(0, p_f, 100), 0.5, dt), i)

        set(drf_eng.ikm, lag(get(drf_eng.ikm, i), math.clamp(0, IKM_TO * get(trq[i]) / TRQ_TO, 100), 0.5, dt), i)
        set(drf_eng.fuel_flow, q * 3600, i)
    end

    -- fuel quantity per wing (acf tanks: 0 = No.12, odd = left, even = right)
    local l = get(tanks[2]) + get(tanks[4]) + get(tanks[6]) + get(tanks[8])
    local r = get(tanks[3]) + get(tanks[5]) + get(tanks[7]) + get(tanks[9])
    local c = get(tanks[1])
    set(drf_fuel.left_kg, l); set(drf_fuel.right_kg, r); set(drf_fuel.c12_kg, c)

    -- РТМС counters: set to a quarter of the fuel on board at load, then integrate the flow
    if not started then
        for i = 1, 4 do set(drf_eng.fuel_left, (l + r + c) / 4, i) end
        started = true
    end
    for i = 1, 4 do
        set(drf_eng.fuel_left, math.max(0, get(drf_eng.fuel_left, i) - get(ff[i]) * dt), i)
    end
end
