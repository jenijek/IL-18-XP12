--[[

  File: glbl_drfs.lua
  -----
  Central dataref registry of the Il-18 (il-18/... namespace), grouped by
  system. Dataref names are a frozen public contract (Hard Rule 1, CLAUDE.md):
  once a name is bound by an OBJ animation, a manipulator or smartcopilot.cfg,
  never rename it.

  Stage 1: only the infrastructure datarefs the shared core helpers need.
  Each system adds its own section here when it is ported.

--]]

-- Main
drf_main = {
  frame_time_old = cGPf(pfx.."time/frame_time"),
  frame_time     = gPf("sim/operation/misc/frame_rate_period"),
}

-- Settings
drf_set = {
  lang         = cGPi(pfx.."set/language"),            -- 0 - ENG, 1 - RUS (read lazily by glbl_draw)
  sound_volume = cGPf(pfx.."set/sound_volume", 1000),  -- master sound volume
}

-- SmartCopilot fallback (see scpMasterProperty in glbl_func.lua)
drf_scp = {
  ismaster = cGPi(pfx.."scp_ismaster"),
}

-- Power buses: placeholders until systems/electrical is ported (СГО-12, ГС-24/ГСР-18000 etc.).
-- Defaults are "powered" so that 3D instruments draw during early cockpit work.
drf_pwr = {
  bus_dc27v  = cGPf(pfx.."power/bus_DC_27_volt", 27),
  bus_ac115v = cGPf(pfx.."power/bus_AC_115_volt", 115),
  bus_ac36v  = cGPf(pfx.."power/bus_AC_36_volt", 36),
}

-- 3D cockpit click zones (ATTR_manip_toggle in il-18_cockpit.obj, converted from the FS9 VC mouse rects).
-- Raw inputs: 0/1 toggled by the manipulators; animations and logic will read them (Hard Rule 1: frozen names).
drf_click = {
  curtain_left      = cGPi(pfx.."cockpit/curtain_left"),
  curtain_right     = cGPi(pfx.."cockpit/curtain_right"),
  wiper_switch      = cGPi(pfx.."cockpit/wiper_switch"),
  cabin_door        = cGPi(pfx.."doors/cabin_door"),
  cargo_hatch       = cGPi(pfx.."doors/cargo_hatch"),
  ladder            = cGPi(pfx.."doors/ladder"),
  rear_door         = cGPi(pfx.."doors/rear_door"),
  oil_radiator_1    = cGPi(pfx.."engine/oil_radiator_1"),
  oil_radiator_2    = cGPi(pfx.."engine/oil_radiator_2"),
  oil_radiator_3    = cGPi(pfx.."engine/oil_radiator_3"),
  oil_radiator_4    = cGPi(pfx.."engine/oil_radiator_4"),
  fuselage_light_ext = cGPi(pfx.."lights/fuselage_light_extend"),
  wing_light_ext     = cGPi(pfx.."lights/wing_light_extend"),
}

-- Engine instruments (owner: systems/powerplant/eng_instr_logic.lua). Arrays [4], engine 1 = left outer.
drf_eng = {
  uprt       = cGPfa(pfx.."eng/uprt_deg", 4),          -- УПРТ-2 fuel-control lever angle, deg (0 ground idle .. 105)
  fuel_press = cGPfa(pfx.."eng/fuel_press", 4),        -- ЭМИ-3Р fuel pressure before injectors, kgf/cm2
  oil_press  = cGPfa(pfx.."eng/oil_press", 4),         -- ЭМИ-3Р oil pressure, kgf/cm2
  oil_temp   = cGPfa(pfx.."eng/oil_temp", 4),      -- ЭМИ-3Р oil inlet temperature, deg C
  ikm        = cGPfa(pfx.."eng/ikm", 4),               -- ИКМ torque-meter pressure, kgf/cm2
  fuel_flow  = cGPfa(pfx.."eng/fuel_flow_kgh", 4),     -- РТМС fuel flow, kg/h
  fuel_left  = cGPfa(pfx.."eng/rtms_counter_kg", 4),   -- РТМС summing counter: fuel remaining for the engine, kg
}

-- Fuel quantity (owner: systems/powerplant/eng_instr_logic.lua until systems/fuel is ported)
drf_fuel = {
  left_kg  = cGPf(pfx.."fuel/left_wing_kg"),     -- СЭТС left wing (tanks 1, 3, 5, 7 of the acf)
  right_kg = cGPf(pfx.."fuel/right_wing_kg"),    -- right wing (tanks 2, 4, 6, 8)
  c12_kg   = cGPf(pfx.."fuel/tank12_kg"),        -- centre tank No.12 (acf tank 0)
}

-- Gear animation (owner: systems/hydraulics/gear_anim.lua). [3]: 1 nose, 2 left, 3 right main (X-Plane gear 0..2).
-- 0 = down and locked, 1 = retracted: without the plugin (Plane Maker) the dataref reads 0 -> gear drawn down.
drf_gear = {
  retract = cGPfa(pfx.."gear/retract", 3),
  -- owner: systems/hydraulics/gear_logic.lua
  handle  = cGPf(pfx.."gear/handle", 1),       -- gear control: 0 up, 1 down
  lock    = cGPfa(pfx.."gear/lock", 3),        -- 1 = leg locked in an end position
}

-- Propellers (owner: systems/powerplant/prop_logic.lua)
drf_prop = {
  stop    = cGPf(pfx.."prop/stop", 1),          -- промежуточный упор: 1 = props on the stop (engaged), 0 = removed
  on_stop = cGPfa(pfx.."prop/on_stop", 4),      -- 1 = blade held by the stop (autorotation / low power in flight)
}

-- Electrical power panel (rear right panel: generators, battery, БОРТ/АЭРОДРОМ, voltmeter selector).
-- Raw inputs (set by systems/electrical/elec_panel_3d.lua clickables, cold-start sync in elec_panel_logic.lua):
--   gen_N_on 0/1 generator switch of engine N; bat_cap 0/1 battery switch guard (1 = open); bat_on 0/1 battery switch;
--   source_sel 0 ВЫКЛ / 1 БОРТ / 2 АЭРОДРОМ; volt_sel voltmeter selector 0 АКК, 1 ГС-24А, 2 РОЗЕТ., 3 I, 4 II,
--   5 ВЫКЛ, 6 III, 7 IV, 8 ШИНА ЗАПУСКА.
-- Indications (owner: systems/electrical/elec_panel_logic.lua): amps, volts, generator lamps.
drf_elec = {
  gen_on     = {cGPi(pfx.."power/gen_1_on"), cGPi(pfx.."power/gen_2_on"), cGPi(pfx.."power/gen_3_on"), cGPi(pfx.."power/gen_4_on")},
  bat_cap    = cGPi(pfx.."power/bat_cap"),
  bat_on     = cGPi(pfx.."power/bat_on"),
  source_sel = cGPi(pfx.."power/source_sel"),
  volt_sel   = cGPi(pfx.."power/volt_sel", 5),
  ind_gen_amp  = cGPfa(pfx.."power/ind_gen_amp", 4),   -- A
  ind_gen_lamp = cGPfa(pfx.."power/ind_gen_lamp", 4),  -- 1 = «генератор не работает» lamp lit
  ind_volt     = cGPf(pfx.."power/ind_volt"),          -- V, voltmeter
  ind_bat_amp  = cGPf(pfx.."power/ind_bat_amp"),       -- A, battery ammeter
}
