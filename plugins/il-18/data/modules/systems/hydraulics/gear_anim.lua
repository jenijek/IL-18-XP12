--[[

  File: gear_anim.lua
  -----
  Drives the gear OBJ animation: il-18/gear/retract[i] = 1 - sim/flightmodel2/gear/deploy_ratio[i].
  The objects use the inverted ratio so that Plane Maker and any view without the plugin show
  the gear down (dataref absent = 0 = down), like the L-39 Lotus gear.

--]]

local deploy = simArray("sim/flightmodel2/gear/deploy_ratio", 3)

function update()
    for i = 1, 3 do
        set(drf_gear.retract, 1 - get(deploy[i]), i)
    end
end
