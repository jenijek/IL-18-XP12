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
