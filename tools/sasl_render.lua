-- Offline SASL3 mock that runs main.lua, updates N frames with given dataref values and records
-- every panel draw call (texture, rotation, clip) in real panel pixels (4096 panel).
-- usage: lua sasl_render.lua <modules dir> <scenario.lua> <out drawlist.txt> [frames]
-- scenario.lua returns { ["sim/..."] = value, ["sim/...[2]"] = value, ... }
local root, scen_path, out_path, frames = arg[1], arg[2], arg[3], tonumber(arg[4] or "30")
moduleDirectory = root
local scen = dofile(scen_path)
local search = {}
local props = {}
local P = {}            -- property metatable marker
local function mkprop(v) return setmetatable({v = v}, P) end
local function prop(name, d)
  if not props[name] then
    local v = scen[name]
    if v == nil then v = d or 0 end
    props[name] = mkprop(v)
  end
  return props[name]
end
function isProperty(p) return getmetatable(p) == P end
function createGlobalPropertyi(n, d) return prop(n, type(d) == "table" and d or d) end
createGlobalPropertyf = createGlobalPropertyi
function createGlobalPropertyfa(n, d)
  local t = {}
  if type(d) == "table" then for i, v in ipairs(d) do t[i] = v end else for i = 1, (d or 1) do t[i] = 0 end end
  return prop(n, t)
end
createGlobalPropertyia = createGlobalPropertyfa
function globalProperty(n) return prop(n) end
globalPropertyi, globalPropertyf, globalPropertyfa, globalPropertyia = globalProperty, globalProperty, globalProperty, globalProperty
function createProperty(v) return mkprop(v) end
function get(p, i)
  local v = p
  if isProperty(p) then v = p.v end
  if type(v) == "function" then v = v() end
  if i and type(v) == "table" then return v[i] or 0 end
  return v
end
function set(p, v, i)
  if i then if type(p.v) ~= "table" then p.v = {} end p.v[i] = v else p.v = v end
end
for _, n in ipairs{"setAircraftPanelRendering","setInteractivity","set3DRendering","setRenderingMode2D","setPanelRenderingMode"} do _G[n] = function() end end
SASL_RENDER_2D_MULTIPASS, SASL_RENDER_PANEL_DEFAULT, SASL_CW_LAYER_FLOATING_WINDOWS = 1, 1, 1
function addSearchPath(p) table.insert(search, p) end
function addSearchResourcesPath(p) end
local function find(name)
  for _, d in ipairs({root, table.unpack(search)}) do
    local f = io.open(d .. "/" .. name, "r"); if f then f:close(); return d .. "/" .. name end
  end
end
-- drawing: offsets of the component being drawn
local ox, oy, k = 0, 0, 1     -- k: scale of the component being drawn (parent size -> position, as SASL does)
local out = assert(io.open(out_path, "w"))
local function img(id) return id end
local gl = {}
function gl.loadImage(name) local p = find(name); if not p then out:write("MISSING ", name, "\n") end return p end
function gl.drawTexture(id, x, y, w, h) out:write(string.format("T %s %.2f %.2f %.2f %.2f\n", id, ox + k * x, oy + k * y, k * w, k * h)) end
function gl.drawRotatedTextureCenter(id, a, rx, ry, x, y, w, h)
  out:write(string.format("R %s %.3f %.2f %.2f %.2f %.2f %.2f %.2f\n", id, a, ox + k * rx, oy + k * ry, ox + k * x, oy + k * y, k * w, k * h))
end
function gl.drawRotatedTexture(id, a, x, y, w, h) gl.drawRotatedTextureCenter(id, a, x + w / 2, y + h / 2, x, y, w, h) end
function gl.setClipArea(x, y, w, h) out:write(string.format("C %.2f %.2f %.2f %.2f\n", ox + k * x, oy + k * y, k * w, k * h)) end
function gl.resetClipArea() out:write("C-\n") end
function gl.getTextureSize() return 1, 1 end
local anyfn = setmetatable({}, {__index = function() return function() return {} end end})
setmetatable(gl, {__index = function() return function() end end})
sasl = setmetatable({gl = gl, al = anyfn, findDataRef = function() return nil end},
                    {__index = function() return function() return {} end end})
loadImage, loadSample = gl.loadImage, function() return {} end
function include(name) dofile(find(name) or error("include: not found " .. name)) end
function findCommand(n) return {name = n} end
function commandOnce(c) end
function registerCommandHandler() end
function contextWindow() return {isVisible = function() return false end, setIsVisible = function() end} end

-- components
local creating = {}
local function construct(name, args)
  local path = find(name .. ".lua") or error("component not found: " .. name)
  local parent = creating[#creating]
  local env = setmetatable({}, {__index = _G})
  env._C = env
  env.components = {}
  for k, v in pairs(args or {}) do env[k] = isProperty(v) and v or mkprop(v) end
  env.defineProperty = function(n, d) if env[n] == nil then env[n] = mkprop(d) end end
  if env.position then local p = get(env.position); env.size = {p[3], p[4]}
  elseif parent then env.size = parent.size; env.position = mkprop({0, 0, env.size[1], env.size[2]}) end
  creating[#creating + 1] = env
  local chunk = assert(loadfile(path, "t", env)); chunk()
  creating[#creating] = nil
  return env
end
setmetatable(_G, {__index = function(_, k)
  if type(k) == "string" and find(k .. ".lua") then return function(args) return construct(k, args) end end
end})
function updateAll(list)
  for _, c in ipairs(list or {}) do
    local u = rawget(c, "update")
    if u then u() else updateAll(rawget(c, "components")) end
  end
end
local function drawAll(list)
  for _, c in ipairs(list or {}) do
    local p = c.position and get(c.position) or {0, 0}
    local sx, sy, sk = ox, oy, k
    ox, oy = ox + k * p[1], oy + k * p[2]
    local sz = rawget(c, "size")
    if type(sz) == "table" and p[3] and sz[1] and sz[1] > 0 then k = k * p[3] / sz[1] end
    local d = rawget(c, "draw")
    if d then d(c) else drawAll(rawget(c, "components")) end
    ox, oy, k = sx, sy, sk
  end
end
cTag = function() return "" end
local ok, err = pcall(dofile, root .. "/main.lua")
if not ok then print("LOAD ERROR: " .. tostring(err)); os.exit(1) end
set(props["sim/operation/misc/frame_rate_period"] or prop("sim/operation/misc/frame_rate_period"), 0.05)
for i = 1, frames do
  local ok2, e2 = xpcall(update, debug.traceback); if not ok2 then print("UPDATE ERROR: " .. tostring(e2)); os.exit(1) end
end
local ok3, e3 = pcall(drawAll, components)
if not ok3 then print("DRAW ERROR: " .. tostring(e3)); os.exit(1) end
out:close()
print("ok: " .. frames .. " frames, drawlist " .. out_path)
