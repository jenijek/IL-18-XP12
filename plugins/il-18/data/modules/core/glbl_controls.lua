--[[

  File: glbl_controls.lua
  -----
  Data-driven interaction-control factories (toggleSwitch / momentaryButton /
  stepButton), generalising the switch/clickable bodies that were hand-wired
  across ~37 modules (electric_panel_2d's busSwitch() was the only parametrized
  precursor). Each factory reproduces the original body exactly -- sound, cursor
  and click-zone semantics preserved.

  No il-18/... datarefs are bound at include time: the factories take dataref
  *handles* and build components only when CALLED, so this file is safe to
  include after glbl_drfs.lua (switch/clickable, Cursors, holdToRepeat,
  playUISound all resolve lazily at call time).

  The SASL2-era `switcher_pushed` debounce is intentionally gone: SASL3 fires
  onMouseDown once per press, so the flag never blocked anything.

--]]
-------------------------------------------------------------------------------
-- toggleSwitch{ position, drf, btnOn, btnOff, sound, state, onToggle }
-- Two-state switch bound to a 0/1 dataref. Generalizes busSwitch().
--   drf      : dataref toggled between 0 and onValue (required unless `state`)
--   onValue  : the "on" value written (default 1; e.g. wiper uses 2)
--   btnOn/Off: textures for the on/off states (optional; click-only if nil)
--   sound    : sample played on toggle (optional)
--   state    : override visual-state getter (defaults to get(drf) ~= 0)
--   onToggle : optional side-effect, called with the new value
--   guard    : optional predicate; toggle (and its sound) only fire when true
--              (e.g. a covered switch that only acts while its cap is open)
-------------------------------------------------------------------------------
-- SmartCopilot: every switch/button built by these factories is registered here; remote_clicks_logic.lua plays the
-- click when the dataref is changed by the other computer (nobody clicked locally).
_G.REMOTE_CLICKS = _G.REMOTE_CLICKS or {}

-- Default click sounds by control type, used when a 3D-panel control did not get an explicit `sound`
-- (several hundred cockpit zones were silent). Each type has its own sample:
--   tumbler  - metal toggle lever          selector - heavy detent of a multi-position rotary switch
--   knob     - light tick of a tuning knob lamp     - soft push of a black lamp/push button
local DEFAULT_SND
local function default_snd()
    if not DEFAULT_SND then
        DEFAULT_SND = {
            tumbler = loadSample('sounds/custom/tumbler.wav'),
            selector = loadSample('sounds/custom/selector.wav'),
            knob = loadSample('sounds/custom/knob_tick.wav'),
            lamp = loadSample('sounds/custom/lamp_btn.wav')
        }
    end
    return DEFAULT_SND
end

-- panels whose rotary zones are multi-position selectors (photos in SmartcoAN24toFix); other rotaries are tuning knobs
local SELECTOR_PANELS = {"anti_ice_3d", "start_panel_3d", "fuel_panel_3d", "electric_panel_3d", "fire_panel_3d",
    "ark11_3d", "curs_mp_3d", "art_horizons_3d", "ap28_3d", "radar_panel_3d", "transponder_3d", "spu_3d", "gpk_panel_3d"}

-- Is the control being built on a 3D panel (and is it a selector panel)? Falls back to "3D" when debug info is unavailable.
local function caller_kind()
    -- the first stack frame outside this file is the panel (or component) that is building the control
    for level = 2, 16 do
        local ok, info = pcall(debug.getinfo, level, "S")
        if not ok or not info then break end
        local src = info.source
        if type(src) == "string" and src ~= "=[C]" and not src:find("glbl_controls", 1, true) then
            if not src:find(".lua", 1, true) then return true, false end -- unrecognisable chunk name: assume 3D
            if not src:find("_3d", 1, true) then return false, false end
            for i = 1, #SELECTOR_PANELS do
                if src:find(SELECTOR_PANELS[i], 1, true) then return true, true end
            end
            return true, false
        end
    end
    return true, false
end

-------------------------------------------------------------------------------
-- Universal click-sound fallback (SmartCopilot / sounds task).
-- Hand-written click zones (clickable / switch / button with their own onMouseDown) were silent unless their author remembered
-- a playUISound(). clickFallback(handler) wraps such a handler: when the handler returns without having played ANY sample
-- (sasl.al.playSample is counted below), a default click of the matching type is played. Handlers that already sound
-- (explicit sample, command observers, factories) are left alone, so nothing clicks twice.
-- Datarefs written by a fallback-sounded click are learned once and registered in REMOTE_CLICKS, so the OTHER
-- SmartCopilot computer clicks too when that dataref changes (remote_clicks_logic.lua).
-- Only 3D-panel handlers and the shared rotary/lever widgets are covered; 2D popup windows keep their own behaviour.
-------------------------------------------------------------------------------
_G.PLAY_COUNT = _G.PLAY_COUNT or 0
_G.NON_CLICK = _G.NON_CLICK or {} -- samples that are not control clicks (wipers, windows ...): they never suppress or count as a click
if not _G.PLAY_COUNT_WRAPPED and sasl and sasl.al and sasl.al.playSample then
    _G.PLAY_COUNT_WRAPPED = true
    local orig_play = sasl.al.playSample
    sasl.al.playSample = function(s, loop)
        if s ~= nil and not _G.NON_CLICK[s] and not loop then _G.PLAY_COUNT = _G.PLAY_COUNT + 1; _G.LAST_PLAY = os.clock(); _G.LAST_SAMPLE = s end
        return orig_play(s, loop)
    end
end

-- Registers a dataref in REMOTE_CLICKS once (the same dataref handle is never listed twice); `sound` is the sample the OTHER
-- SmartCopilot computer clicks with when the dataref changes there.
local REMOTE_SEEN = {}
function _G.registerRemoteClick(drf, sound, isGuess)
    if drf == nil or sound == nil or type(drf) == "function" or type(drf) == "number" then return end
    local e = REMOTE_SEEN[drf]
    if e then
        -- a guessed sample (registered at build time) is replaced by the sample the local click really played
        if e.guess and not isGuess then e.entry.sound = sound; e.guess = false end
        return
    end
    local entry = {drf = drf, sound = sound}
    REMOTE_SEEN[drf] = {entry = entry, guess = isGuess and true or false}
    _G.REMOTE_CLICKS[#_G.REMOTE_CLICKS + 1] = entry
end

-- Selector panel or tuning-knob panel? Looks up the call stack for the 3D panel that is building the component.
function _G.remoteDefaultKind()
    for level = 2, 25 do
        local ok, info = pcall(debug.getinfo, level, "S")
        if not ok or not info then break end
        local src = info.source
        if type(src) == "string" and src:find("_3d", 1, true) then
            for i = 1, #SELECTOR_PANELS do
                if src:find(SELECTOR_PANELS[i], 1, true) then return "selector" end
            end
            return "knob"
        end
    end
    return "knob"
end
function _G.remoteDefaultSample(kind)
    return default_snd()[kind or "knob"]
end

local FALLBACK_KIND = {} -- handler source -> false (no fallback) / "selector" / "knob"
local function fallback_kind(handler)
    local ok, src = pcall(function() return debug.getinfo(handler, "S").source end)
    if not ok or type(src) ~= "string" then return false end
    local cached = FALLBACK_KIND[src]
    if cached ~= nil then return cached end
    local kind = false
    if src:find("_3d", 1, true) then
        kind = "knob"
        for i = 1, #SELECTOR_PANELS do
            if src:find(SELECTOR_PANELS[i], 1, true) then kind = "selector"; break end
        end
    elseif src:find("rotary", 1, true) or src:find("lever", 1, true) then
        kind = "knob"
    end
    FALLBACK_KIND[src] = kind
    return kind
end

function _G.clickFallback(handler)
    if type(handler) ~= "function" then return handler end
    local kind = fallback_kind(handler)
    if not kind then return handler end
    local learned = false
    return function(...)
        local before = _G.PLAY_COUNT
        -- datarefs the click writes (first press: also handed to the other SmartCopilot computer) and whether any really changed:
        -- a click that only re-writes the current value (end stop of a 2/3-position switch) gets no default click
        local rec, nsets, changed = {}, 0, false
        local oset = _G.set
        _G.set = function(d, v)
            nsets = nsets + 1
            local okc, cur = pcall(get, d)
            if not okc or cur ~= v then changed = true end
            rec[#rec + 1] = d
            return oset(d, v)
        end
        local ok, r = pcall(handler, ...)
        _G.set = oset
        if not ok then error(r) end
        local idle = nsets > 0 and not changed
        local smp
        if r ~= false and not idle and _G.PLAY_COUNT == before then
            smp = default_snd()[kind]
            playUISound(smp)
        elseif _G.PLAY_COUNT ~= before then
            smp = _G.LAST_SAMPLE
        end
        if not learned then
            learned = true
            if smp and r ~= false then
                local seen, count = {}, 0
                for i = 1, #rec do
                    if not seen[rec[i]] and count < 3 then
                        seen[rec[i]] = true; count = count + 1
                        _G.registerRemoteClick(rec[i], smp)
                    end
                end
            end
        end
        return r
    end
end

function _G.toggleSwitch(t)
    local drf, sound, onToggle, guard = t.drf, t.sound, t.onToggle, t.guard
    if not sound then
        local is3d = caller_kind()
        if is3d then sound = default_snd().tumbler end
    end
    if drf and sound then _G.REMOTE_CLICKS[#_G.REMOTE_CLICKS + 1] = {drf = drf, sound = sound} end
    local onValue = t.onValue ~= nil and t.onValue or 1
    -- `lit = true` uses the backlit switch variant (textureLit) instead of switch.
    local comp = t.lit and switchLit or switch
    return comp {
        position = t.position,
        visible = t.visible,
        state = t.state or function()
            return get(drf) ~= 0
        end,
        btnOn = t.btnOn,
        btnOff = t.btnOff,
        -- SASL3 fires onMouseDown once per press, so no debounce guard is needed.
        onMouseDown = function()
            if not guard or guard() then
                playUISound(sound)
                local nv = (get(drf) ~= 0) and 0 or onValue
                set(drf, nv)
                if onToggle then
                    onToggle(nv)
                end
            end
            return true
        end
    }
end

-------------------------------------------------------------------------------
-- momentaryButton{ position, drf, onValue, offValue, sound, soundUp, cursor }
-- Push-to-make: sets drf to onValue (default 1) on press, offValue (default 0)
-- on release. `sound` plays on press, `soundUp` on release (both optional).
-------------------------------------------------------------------------------
function _G.momentaryButton(t)
    local drf = t.drf
    local onValue = t.onValue ~= nil and t.onValue or 1
    local offValue = t.offValue ~= nil and t.offValue or 0
    local sound, soundUp = t.sound, t.soundUp
    if not sound and not soundUp then
        local is3d = caller_kind()
        if is3d then sound = default_snd().lamp end
    end
    if drf and (sound or soundUp) then
        _G.REMOTE_CLICKS[#_G.REMOTE_CLICKS + 1] = {drf = drf, sound = sound, soundUp = soundUp, on = onValue}
    end
    return clickable {
        position = t.position,
        cursor = t.cursor or Cursors.HAND,
        onMouseDown = function()
            set(drf, onValue)
            playUISound(sound)
            return true
        end,
        onMouseUp = function()
            set(drf, offValue)
            playUISound(soundUp)
            return true
        end
    }
end

-------------------------------------------------------------------------------
-- stepButton{ position, cursor, sound, onStep, repeating }
-- A single click zone (no texture) that runs onStep() then plays `sound` on
-- press. With repeating=true it auto-repeats while held at SASL2 cadence
-- (holdToRepeat). This is the building block for rotary knob halves, frequency
-- tuners and up/down tumbler arrows — two stepButtons make one knob/tumbler.
--   onStep : function performing the value change (clamp/wrap lives here)
-------------------------------------------------------------------------------
function _G.stepButton(t)
    local sound, onStep = t.sound, t.onStep
    local defaulted = false
    if not sound then
        local is3d, selector = caller_kind()
        if is3d then sound = selector and default_snd().selector or default_snd().knob; defaulted = true end
    end
    local learned = false
    local function doStep()
        local before = _G.PLAY_COUNT
        local own_sample, res
        -- While onStep runs: remember the datarefs it writes (first press: for the other SmartCopilot computer), whether any of
        -- them really CHANGED, and hold back the clicks it plays itself. A press that changes nothing (end stop of a 2/3-position
        -- switch or of a clamped knob) is silent; a press that sets nothing at all keeps the old behaviour (command buttons).
        local rec, nsets, changed = {}, 0, false
        local oset, oplay = _G.set, sasl.al.playSample
        local held = {}
        _G.set = function(d, v)
            nsets = nsets + 1
            local okc, cur = pcall(get, d)
            if not okc or cur ~= v then changed = true end
            rec[#rec + 1] = d
            return oset(d, v)
        end
        sasl.al.playSample = function(smp, loop)
            if loop then return oplay(smp, loop) end
            held[#held + 1] = smp
        end
        local ok, err = pcall(onStep)
        _G.set = oset
        sasl.al.playSample = oplay
        if not ok then error(err) end
        res = err
        local silent = (res == false) or (nsets > 0 and not changed)
        if not silent then
            for i = 1, #held do oplay(held[i], false) end
            if #held > 0 then own_sample = held[#held] end
        end
        if not learned then
            learned = true
            local seen, count = {}, 0
            for i = 1, #rec do
                if not seen[rec[i]] and count < 3 then
                    seen[rec[i]] = true; count = count + 1
                    _G.registerRemoteClick(rec[i], own_sample or sound)
                end
            end
        end
        if silent then return end
        -- a default sample is only a fallback: when onStep played its own click, do not click twice
        if not (defaulted and #held > 0) then playUISound(sound) end
    end
    return clickable {
        position = t.position,
        cursor = t.cursor,
        onMouseDown = function()
            doStep();
            return true
        end,
        onMouseHold = t.repeating and holdToRepeat(doStep) or nil
    }
end
