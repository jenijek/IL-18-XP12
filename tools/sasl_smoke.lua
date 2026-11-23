-- Minimal SASL3 mock: loads main.lua the way SASL does and runs a few frames.
local root = arg[1]                       -- .../plugins/il-18/data/modules
moduleDirectory = root
local search = {}
local props, warns = {}, 0
local function prop(name, v) props[name] = props[name] or {v = v or 0}; return props[name] end
function createGlobalPropertyi(n, d) return prop(n, d) end
function createGlobalPropertyf(n, d) return prop(n, d) end
function createGlobalPropertyfa(n, d) return prop(n, d) end
function createGlobalPropertyia(n, d) return prop(n, d) end
function globalProperty(n) return prop(n) end
globalPropertyi, globalPropertyf, globalPropertyfa = globalProperty, globalProperty, globalProperty
function get(p) if type(p) == "table" then return p.v else return p end end
function set(p, v) p.v = v end
for _, n in ipairs{"setAircraftPanelRendering","setInteractivity","set3DRendering","setRenderingMode2D","setPanelRenderingMode"} do _G[n] = function() end end
SASL_RENDER_2D_MULTIPASS, SASL_RENDER_PANEL_DEFAULT, SASL_CW_LAYER_FLOATING_WINDOWS = 1, 1, 1
function addSearchPath(p) table.insert(search, p) end
function addSearchResourcesPath(p) end
function loadImage() return {} end
function loadSample() return {} end
local anyfn = setmetatable({}, {__index = function() return function() return {} end end})
sasl = setmetatable({gl = anyfn, al = anyfn, findDataRef = function() return nil end},
                    {__index = function() return function() return {} end end})
local function find(name)
  for _, d in ipairs({root, table.unpack(search)}) do
    local f = io.open(d .. "/" .. name, "r"); if f then f:close(); return d .. "/" .. name end
  end
end
function include(name)
  local p = find(name) or error("include: not found " .. name)
  dofile(p)
end
function findCommand(n) return {name = n} end
function commandOnce(c) end
function registerCommandHandler() end
function contextWindow(t) return {isVisible = function() return false end, setIsVisible = function() end} end
function updateAll(list) for _, c in ipairs(list or {}) do local u = rawget(c, "update"); if u then u() else updateAll(rawget(c, "components")) end end end
-- component constructors: name {} -> load name.lua into its own env (like SASL components)
setmetatable(_G, {__index = function(_, k)
  if type(k) == "string" and find(k .. ".lua") then
    return function(args)
      local env = setmetatable({}, {__index = _G})
      env.defineProperty = function(n, d) if rawget(env, n) == nil then env[n] = d end end
      env.components = {}
      for kk, vv in pairs(args or {}) do env[kk] = vv end
      local chunk = assert(loadfile(find(k .. ".lua"), "t", env)); chunk()
      return env
    end
  end
  return nil
end})
local ok, err = pcall(dofile, root .. "/main.lua")
if not ok then print("LOAD ERROR: " .. tostring(err)); os.exit(1) end
for i = 1, 5 do local ok2, e2 = pcall(update); if not ok2 then print("UPDATE ERROR: " .. tostring(e2)); os.exit(1) end end
local n = 0; for _ in pairs(props) do n = n + 1 end
print("main.lua loaded, 5 frames OK, datarefs created: " .. n)
for k in pairs(props) do io.write(k, "  ") end print()
