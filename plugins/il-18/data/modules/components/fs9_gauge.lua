--[[

  File: fs9_gauge.lua
  -----
  Draws one FS9 gauge (STT / IL18 artwork, catalogue in core/fs9_gauge_data.lua) into its
  3D-panel rectangle. The layers keep the FS9 draw order and geometry; an instrument module
  only supplies the drivers:

    fs9_gauge {
      position = {x, y, w, h},            -- panel rectangle (docs/gauges_panel_map.csv)
      gauge    = "stt_il18_v2_1!EMI_3R_Eng1",
      drivers  = {
        [4773]       = { angle = function() return dial_deg end },  -- every layer with res 4773
        ["4752@53"]  = { angle = ... },                              -- res 4752 at FS x = 53 only
        [24613]      = { dy = function() return px end, clip = {x, y, w, h} },
        [4837]       = { show = function() return lamp_on end },
      },
    }

  Driver fields (all optional, values or functions):
    angle  dial angle, degrees clockwise from 12 o'clock (FS needle bitmaps point to 3 o'clock)
    value  instead of angle, for XML gauges: looked up in the layer's <Nonlinearity> table (nl)
    rot    extra rotation of a non-needle layer about (px, py) (FS coords), degrees clockwise
    px,py  rotation centre for rot (default: layer centre)
    dx,dy  shift in FS pixels (dy positive = down, as in FS)
    clip   {x, y, w, h} FS-pixel window the layer is clipped to (drums, tapes, moving cards)
    show   false hides the layer
    frame  icon frame, 0-based (layers with n > 1: images res, res+1, ...); every layer of that res follows it
    color  tint {r, g, b, a}

--]]

defineProperty("gauge")
defineProperty("drivers", {})

local WHITE = {1, 1, 1, 1}
local spec, layers, W, H

local function val(v)
    if type(v) == "function" then return v() end
    return v
end

local function build()
    spec = FS9G and FS9G[get(gauge)]
    if not spec then
        print("[il-18] fs9_gauge: unknown gauge " .. tostring(get(gauge)) .. " " .. cTag(_C))
        layers = {}
        return
    end
    W, H = spec.size[1], spec.size[2]
    local drv = get(drivers) or {}
    layers = {}
    for _, l in ipairs(spec.layers) do
        local img = sasl.gl.loadImage(l.img)
        if img then
            local d = drv[l.res .. "@" .. l.x] or drv[l.res] or {}
            local e = {l = l, img = img, d = d}
            if d.frame ~= nil then
                -- frame images: the icon's n (a static background of the same res uses the icon's count)
                local n = l.n or 1
                if n == 1 then
                    for _, o in ipairs(spec.layers) do if o.res == l.res and (o.n or 1) > 1 then n = o.n end end
                end
                e.frames = {[0] = img}
                local dir = l.img:match("^(.*/)")
                for k = 1, n - 1 do e.frames[k] = sasl.gl.loadImage(dir .. (l.res + k) .. ".png") end
                e.nfr = n
            end
            layers[#layers + 1] = e
        end
    end
end

function draw(self)
    if not layers then build() end
    local sx, sy = size[1] / W, size[2] / H
    for _, e in ipairs(layers) do
        local l, d = e.l, e.d
        if d.show == nil or val(d.show) then
            local dx, dy = val(d.dx) or 0, val(d.dy) or 0
            local color = val(d.color) or WHITE
            local img = e.img
            if e.frames then
                local k = math.floor((val(d.frame) or 0) + 0.5)
                img = e.frames[math.max(0, math.min(e.nfr - 1, k))] or img
            end
            local clip = d.clip
            if clip then
                sasl.gl.setClipArea(clip[1] * sx, (H - clip[2] - clip[4]) * sy, clip[3] * sx, clip[4] * sy)
            end
            -- top-left of the bitmap in FS coordinates
            local x0, y0 = l.x - l.ox + dx, l.y - l.oy + dy
            local rx, ry, rw, rh = x0 * sx, (H - y0 - l.h) * sy, l.w * sx, l.h * sy
            if l.t == "needle" then
                -- rotate about the FS pivot point (layer position). C gauges' needle bitmaps point to
                -- 3 o'clock; XML gauges say so in pt ("N" = 12 o'clock). value + the XML nl table -> angle.
                local a = val(d.angle)
                if a == nil and d.value ~= nil and l.nl then a = lut(l.nl, val(d.value)) end
                local ang = (a or 0) - ((l.pt == "N") and 0 or 90)
                sasl.gl.drawRotatedTextureCenter(img, ang, (l.x + dx) * sx, (H - l.y - dy) * sy, rx, ry, rw, rh, color)
            elseif d.rot then
                local px, py = val(d.px) or (x0 + l.w / 2), val(d.py) or (y0 + l.h / 2)
                sasl.gl.drawRotatedTextureCenter(img, val(d.rot), px * sx, (H - py) * sy, rx, ry, rw, rh, color)
            else
                sasl.gl.drawTexture(img, rx, ry, rw, rh, color)
            end
            if clip then sasl.gl.resetClipArea() end
        end
    end
end
