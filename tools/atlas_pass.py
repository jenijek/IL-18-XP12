#!/usr/bin/env python3
"""Atlas / DDS / PBR pass over the OBJ8 objects made by build_xp_objects.py.

Usage: atlas_pass.py in_dir out_dir [livery_name=livery_texture_dir ...]
  in_dir : output of build_xp_objects.py (objects/*.obj, objects/*.png, il-18_cockpit.obj)
  out_dir: aircraft folder to write objects/ and il-18_cockpit.obj into

What it does
  * packs the 1024x1024 source textures four to a 2048x2048 page (native resolution kept;
    each cell is 1008 px + 8 px edge padding, so mip levels never bleed between cells);
  * merges all objects that share a page into ONE OBJ8 (fewer objects / draw calls = more FPS);
  * triangles whose UVs tile (span > 1) cannot live in an atlas: they go to *_tile objects that keep
    their own wrapping texture;
  * writes DDS (DXT1 opaque / DXT5 with alpha) with a full, gamma-correct mip chain;
  * writes X-Plane 12 PBR maps (NORMAL_METALNESS): RGB = normal, B = metalness, A = gloss;
    exterior gets a subtle panel relief from luminance, the cockpit a flat normal (no embossed text);
  * LIT pages for every page that contains a night-lit texture (_l), black elsewhere;
  * liveries: pages that contain a livery-specific texture are rebuilt per livery.
"""
import sys, os, io, re, json, math, struct, shutil
import numpy as np
from PIL import Image

PAGE, CELL, PAD = 2048, 1024, 8
INNER = CELL - 2 * PAD

# ------------------------------------------------------------------ OBJ8 io
def read_obj8(p):
    hdr = {"TEXTURE": None, "TEXTURE_LIT": None}
    V = []; I = []; cmds = []
    for line in open(p):
        s = line.split()
        if not s: continue
        k = s[0]
        if k in ("TEXTURE", "TEXTURE_LIT"): hdr[k] = s[1]
        elif k == "VT": V.append([float(x) for x in s[1:9]])
        elif k in ("IDX10", "IDX"): I += map(int, s[1:])
        elif k in ("I", "800", "OBJ", "POINT_COUNTS"): pass
        else: cmds.append(line.rstrip("\n"))
    # split command stream into groups: (header cmds, (offset,count), footer cmds)
    groups = []; pend = []
    for c in cmds:
        if c.startswith("TRIS "):
            _, a, n = c.split(); groups.append([pend, (int(a), int(n)), []]); pend = []
        else:
            if groups and (c.startswith("ANIM_end") or c.startswith("ATTR_no_cockpit") or c.startswith("ATTR_manip_none")) and not pend:
                groups[-1][2].append(c)
            else:
                pend.append(c)
    if pend and groups: groups[-1][2] += pend
    return hdr, np.array(V).reshape(-1, 8), I, groups

class Out:
    def __init__(s, name, tex, lit=None, nml=None, extra=()):
        s.name, s.tex, s.lit, s.nml, s.extra = name, tex, lit, nml, list(extra)
        s.vt = []; s.vmap = {}; s.groups = []
    def add(s, tris, header, footer):
        idx = []
        for tri in tris:
            for v in tri:
                k = tuple(round(float(x), 5) for x in v)
                if k not in s.vmap: s.vmap[k] = len(s.vt); s.vt.append(k)
                idx.append(s.vmap[k])
        if idx: s.groups.append((header, idx, footer))
    def tris(s): return sum(len(g[1]) for g in s.groups) // 3
    def write(s, path):
        allidx = []; cmds = []
        # merge consecutive groups with identical (empty) header/footer into one TRIS batch
        for header, idx, footer in s.groups:
            if not header and not footer and cmds and cmds[-1].startswith("TRIS ") and cmds[-1].endswith("#plain"):
                a, n = map(int, cmds[-1].split()[1:3]); cmds[-1] = "TRIS %d %d #plain" % (a, n + len(idx))
            else:
                cmds += header; cmds.append("TRIS %d %d%s" % (len(allidx), len(idx), " #plain" if not header and not footer else ""))
                cmds += footer
            allidx += idx
        cmds = [c.replace(" #plain", "") for c in cmds]
        if s.name.startswith("ext"):
            # exterior model carries FS's simple cockpit + crew: never draw it from the 3D cockpit (view_type 1026).
            # Keyed on the view type, not view_is_external, so that Plane Maker (not a 3D-cockpit view) shows it.
            cmds = ["ANIM_begin", "ANIM_hide 1026 1026 sim/graphics/view/view_type"] + cmds + ["ANIM_end"]
        if s.name.startswith("int"):
            # interior (VC + the VC's own copies of wings/engines/props) is the inside-view model; outside, FS's
            # exterior model with its simple cockpit takes over -> never draw both (duplicates, z-fighting, fps)
            cmds = ["ANIM_begin", "ANIM_hide 1 1 sim/graphics/view/view_is_external"] + cmds + ["ANIM_end"]
        if s.lit and s.name.startswith("int_"):
            # night-lit cockpit maps follow the panel lighting rheostat (SASL will drive it later)
            cmds = ["ATTR_light_level 0 1 sim/cockpit2/switches/panel_brightness_ratio[0]"] + cmds
        with open(path, "w", newline="\n") as f:
            f.write("I\n800\nOBJ\n\nTEXTURE %s\n" % s.tex)
            if s.lit: f.write("TEXTURE_LIT %s\n" % s.lit)
            if s.nml: f.write("TEXTURE_NORMAL %s\nNORMAL_METALNESS\n" % s.nml)
            for e in s.extra: f.write(e + "\n")
            f.write("\nPOINT_COUNTS %d 0 0 %d\n\n" % (len(s.vt), len(allidx)))
            for v in s.vt: f.write("VT %.5f %.5f %.5f %.4f %.4f %.4f %.5f %.5f\n" % v)
            f.write("\n"); i = 0
            while i + 10 <= len(allidx): f.write("IDX10 " + " ".join(map(str, allidx[i:i+10])) + "\n"); i += 10
            while i < len(allidx): f.write("IDX %d\n" % allidx[i]); i += 1
            f.write("\n" + "\n".join(cmds) + "\n")

# ------------------------------------------------------------------ DDS writer with mips
def _dxt_payload(im, fmt):
    b = io.BytesIO(); im.save(b, format="DDS", pixel_format=fmt); return b.getvalue()[128:]

def to_linear(a): return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
def to_srgb(a): return np.where(a <= 0.0031308, a * 12.92, 1.055 * np.power(np.clip(a, 0, 1), 1 / 2.4) - 0.055)

def mip_chain(im):
    """Gamma-correct 2x2 box mips down to 4x4 (RGB in linear space, alpha linear)."""
    a = np.asarray(im.convert("RGBA"), np.float32) / 255.0
    lin = a.copy(); lin[..., :3] = to_linear(a[..., :3])
    out = [im.convert("RGBA")]
    while lin.shape[0] > 4 and lin.shape[1] > 4:
        lin = 0.25 * (lin[0::2, 0::2] + lin[1::2, 0::2] + lin[0::2, 1::2] + lin[1::2, 1::2])
        s = lin.copy(); s[..., :3] = to_srgb(lin[..., :3])
        out.append(Image.fromarray((np.clip(s, 0, 1) * 255 + .5).astype(np.uint8), "RGBA"))
    return out

def write_dds(im, path, alpha):
    fmt = "DXT5" if alpha else "DXT1"
    mips = mip_chain(im)
    w, h = im.size
    data = b"".join(_dxt_payload(m if alpha else m.convert("RGB").convert("RGBA"), fmt) for m in mips)
    blk = 16 if alpha else 8
    flags = 0x1 | 0x2 | 0x4 | 0x1000 | 0x20000 | 0x80000
    hdr = struct.pack("<4sIIIIIII", b"DDS ", 124, flags, h, w, max(1, w // 4) * max(1, h // 4) * blk, 0, len(mips))
    hdr += b"\0" * 44
    hdr += struct.pack("<II4sIIIII", 32, 0x4, fmt.encode(), 0, 0, 0, 0, 0)
    hdr += struct.pack("<IIIII", 0x1000 | 0x8 | 0x400000, 0, 0, 0, 0)
    open(path, "wb").write(hdr + data)


def _clip(poly, axis, val, keep_greater):
    out = []
    n = len(poly)
    for i in range(n):
        a, b = poly[i], poly[(i + 1) % n]
        ina = (a[axis] >= val) if keep_greater else (a[axis] <= val)
        inb = (b[axis] >= val) if keep_greater else (b[axis] <= val)
        if ina: out.append(a)
        if ina != inb:
            t = (val - a[axis]) / (b[axis] - a[axis])
            c = a + (b - a) * t
            c[3:6] /= (np.linalg.norm(c[3:6]) or 1.0)
            out.append(c)
    return out

def split_uv(tri):
    """Clip a triangle against the integer UV grid; return triangles each inside one UV cell."""
    us = [v[6] for v in tri]; vs = [v[7] for v in tri]
    res = []
    for iu in range(math.floor(min(us)), math.ceil(max(us))):
        for iv in range(math.floor(min(vs)), math.ceil(max(vs))):
            poly = [np.array(v, float) for v in tri]
            for axis, val, g in ((6, iu, True), (6, iu + 1, False), (7, iv, True), (7, iv + 1, False)):
                poly = _clip(poly, axis, val, g)
                if len(poly) < 3: break
            if len(poly) < 3: continue
            for k in range(1, len(poly) - 1):
                res.append([poly[0].copy(), poly[k].copy(), poly[k + 1].copy()])
    return res

# ------------------------------------------------------------------ pages
def cell_image(src_png, size=INNER):
    im = Image.open(src_png).convert("RGBA").resize((size, size), Image.LANCZOS)
    # edge padding by clamping
    a = np.asarray(im); a = np.pad(a, ((PAD, PAD), (PAD, PAD), (0, 0)), mode="edge")
    return Image.fromarray(a, "RGBA")

def build_page(cells, texdir, lit=False, glass=False):
    page = Image.new("RGBA", (PAGE, PAGE), (0, 0, 0, 0 if glass else 255))
    for (cx, cy), name in cells.items():
        if name is None: continue
        p = os.path.join(texdir, name)
        if not os.path.exists(p): continue
        page.paste(cell_image(p), (cx * CELL, cy * CELL))
    return page

def pbr_map(page_rgba, exterior, glass=False):
    a = np.asarray(page_rgba.convert("RGBA"), np.float32) / 255.0
    n = np.zeros(a.shape[:2] + (4,), np.float32)
    if exterior:
        lum = a[..., :3] @ np.array([.299, .587, .114], np.float32)
        # high-pass of luminance -> panel lines / rivets only, very subtle
        blur = np.asarray(Image.fromarray((lum * 255).astype(np.uint8)).resize((PAGE // 8, PAGE // 8), Image.BILINEAR)
                          .resize((PAGE, PAGE), Image.BILINEAR), np.float32) / 255.0
        hgt = np.clip(lum - blur, -0.25, 0.25)
        gx = np.zeros_like(hgt); gy = np.zeros_like(hgt)
        gx[:, 1:-1] = hgt[:, 2:] - hgt[:, :-2]; gy[1:-1, :] = hgt[:-2, :] - hgt[2:, :]
        k = 2.0
        nx, ny = -gx * k, -gy * k; nz = np.ones_like(nx)
        l = np.sqrt(nx * nx + ny * ny + nz * nz); nx, ny = nx / l, ny / l
        n[..., 0] = nx * .5 + .5; n[..., 1] = ny * .5 + .5
        n[..., 2] = 0.0                      # metalness: painted skin
        n[..., 3] = 0.55                     # gloss
    elif glass:
        n[..., 0] = .5; n[..., 1] = .5; n[..., 2] = 0.0; n[..., 3] = 0.95   # smooth glass
    else:
        n[..., 0] = .5; n[..., 1] = .5; n[..., 2] = 0.0; n[..., 3] = 0.30
    return Image.fromarray((np.clip(n, 0, 1) * 255 + .5).astype(np.uint8), "RGBA")

# ------------------------------------------------------------------ main
def main():
    src, dst = sys.argv[1], sys.argv[2]
    liveries = dict(a.split("=", 1) for a in sys.argv[3:])
    sobj = os.path.join(src, "objects"); dobj = os.path.join(dst, "objects")
    os.makedirs(dobj, exist_ok=True)
    manifest = dict(pages={}, objects={}, tile_objects=[], liveries={})

    # ---- load objects
    objs = {}
    for f in sorted(os.listdir(sobj)):
        if f.endswith(".obj"):
            objs[f[:-4]] = read_obj8(os.path.join(sobj, f))
    cockpit = read_obj8(os.path.join(src, "il-18_cockpit.obj"))

    # ---- triangle usage per texture and atlas-ability
    def tri_iter(V, I, groups):
        for g in groups:
            a, n = g[1]
            for k in range(a, a + n, 3): yield g, (I[k], I[k+1], I[k+2])
    usage = {}
    for name, (hdr, V, I, groups) in objs.items():
        t = hdr["TEXTURE"]; usage.setdefault(t, 0); usage[t] += sum(g[1][1] for g in groups) // 3

    # ---- assign textures to pages: exterior / interior / alpha families, four per page by usage
    def family(name):
        scope = "ext" if name.startswith("ext_") else "int"      # vcx_* (exterior seen from the cockpit) -> inside view
        return scope + ("glass" if "_glass" in name else "")
    fam = {}
    for name, (hdr, V, I, groups) in objs.items():
        fam.setdefault(family(name), set()).add(hdr["TEXTURE"])
    page_of = {}   # (family, texture) -> (page, cell)
    pages = {}
    for f, texs in fam.items():
        order = sorted(texs, key=lambda t: (-usage.get(t, 0), t))     # name breaks ties: deterministic pages
        for i, t in enumerate(order):
            pname = "%s_atlas%d" % (f, i // 4 + 1)
            cell = ((i % 4) % 2, (i % 4) // 2)
            page_of[(f, t)] = (pname, cell)
            pages.setdefault(pname, {"family": f, "cells": {}})["cells"][cell] = t

    # ---- LIT per texture (from source objects)
    lit_of = {}
    for name, (hdr, V, I, groups) in objs.items():
        if hdr["TEXTURE_LIT"]: lit_of[hdr["TEXTURE"]] = hdr["TEXTURE_LIT"]

    # ---- build merged objects
    outs = {}
    def out_for(pname):
        if pname not in outs:
            fmly = pages[pname]["family"]
            has_lit = any(lit_of.get(t) for t in pages[pname]["cells"].values())
            glass = fmly.endswith("glass")
            extra = []
            if glass: extra = ["GLOBAL_specular 1.0", "BLEND_GLASS", "RAIN_scale 0.7"]
            elif fmly == "ext": extra = ["GLOBAL_specular 0.6", "ATTR_layer_group objects 0"]
            o = Out(pname.replace("_atlas", "_part"), pname + ".dds",
                    pname + "_lit.dds" if has_lit else None, pname + "_nml.png", extra)
            outs[pname] = o
        return outs[pname]
    tiles = {}
    clickable = []      # (source texture png, header, footer, [tris with original UVs])
    for name, (hdr, V, I, groups) in objs.items():
        t = hdr["TEXTURE"]
        f = family(name)
        pname, (cx, cy) = page_of[(f, t)]
        animated = name == "ext_props"
        if name in ("ext_props", "vcx_props"):
            # FS9 spinners/hubs: drawn by objects/ext_props_an24.obj (tools/an24_props.py) on the props sheet.
            # Skipped only here, after the page assignment, so the atlas pages stay as they were.
            continue
        for g in groups:
            header, (a, n), footer = g
            if any(h.startswith("ATTR_manip_") and not h.startswith("ATTR_manip_none") for h in header):
                tris = []
                for k in range(a, a + n, 3):
                    tri = [V[I[k]].copy(), V[I[k+1]].copy(), V[I[k+2]].copy()]
                    us = [v[6] for v in tri]; vs = [v[7] for v in tri]
                    if max(us) - math.floor(min(us) + 1e-4) <= 1.0005 and max(vs) - math.floor(min(vs) + 1e-4) <= 1.0005:
                        tris.append(tri)
                    else:
                        tris += split_uv(tri)
                for tri in tris:   # bring every triangle into the [0,1] repeat
                    su = math.floor(sum(v[6] for v in tri) / 3); sv = math.floor(sum(v[7] for v in tri) / 3)
                    for v in tri: v[6] = min(max(v[6] - su, 0), 1); v[7] = min(max(v[7] - sv, 0), 1)
                clickable.append((t, header, footer, tris))
                continue
            ok_tris, tile_tris = [], []
            for k in range(a, a + n, 3):
                tri = [V[I[k]].copy(), V[I[k+1]].copy(), V[I[k+2]].copy()]
                us = [v[6] for v in tri]; vs = [v[7] for v in tri]
                su, sv = math.floor(min(us) + 1e-4), math.floor(min(vs) + 1e-4)
                if max(us) - su <= 1.0005 and max(vs) - sv <= 1.0005:
                    for v in tri:
                        u0 = min(max(v[6] - su, 0), 1); v0 = min(max(v[7] - sv, 0), 1)
                        v[6] = (cx * CELL + PAD + u0 * INNER) / PAGE
                        # page row cy counts from the top; OBJ t counts from the bottom
                        v[7] = ((1 - cy) * CELL + PAD + v0 * INNER) / PAGE
                    ok_tris.append(tri)
                else:
                    # split along integer UV lines so every piece fits one texture repeat
                    for piece in split_uv(tri):
                        us2 = [v[6] for v in piece]; vs2 = [v[7] for v in piece]
                        su2 = math.floor(sum(us2) / 3); sv2 = math.floor(sum(vs2) / 3)
                        for v in piece:
                            u0 = min(max(v[6] - su2, 0), 1); v0 = min(max(v[7] - sv2, 0), 1)
                            v[6] = (cx * CELL + PAD + u0 * INNER) / PAGE
                            v[7] = ((1 - cy) * CELL + PAD + v0 * INNER) / PAGE
                        ok_tris.append(piece)
            if ok_tris: out_for(pname).add(ok_tris, header, footer)
            if tile_tris:
                tk = name + "_tile"
                if tk not in tiles:
                    tiles[tk] = Out(tk, os.path.splitext(t)[0] + ".dds", None, None,
                                    ["ATTR_layer_group objects 0"] if name.startswith("ext_") else [])
                    tiles[tk].src_tex = t
                tiles[tk].add(tile_tris, header, footer)

    # ---- write page textures
    for pname, pg in pages.items():
        fmly = pg["family"]
        img = build_page(pg["cells"], sobj, glass=fmly.endswith("glass"))
        glass = fmly.endswith("glass")
        write_dds(img, os.path.join(dobj, pname + ".dds"), alpha=glass)
        pbr_map(img, fmly == "ext", glass).save(os.path.join(dobj, pname + "_nml.png"))
        if any(lit_of.get(t) for t in pg["cells"].values()):
            lcells = {c: lit_of.get(t) for c, t in pg["cells"].items()}
            write_dds(build_page(lcells, sobj), os.path.join(dobj, pname + "_lit.dds"), alpha=False)
        manifest["pages"][pname] = {"%d,%d" % c: t for c, t in pg["cells"].items()}
    for tk, o in tiles.items():
        im = Image.open(os.path.join(sobj, o.src_tex)).convert("RGBA")
        write_dds(im, os.path.join(dobj, o.tex), alpha=False)
        manifest["tile_objects"].append(dict(object=tk, texture=o.tex, tris=o.tris()))

    # ---- write objects (props stay separate because they animate)
    for pname, o in outs.items():
        o.write(os.path.join(dobj, o.name + ".obj")); manifest["objects"][o.name + ".obj"] = o.tris()
    for tk, o in tiles.items():
        o.write(os.path.join(dobj, tk + ".obj")); manifest["objects"][tk + ".obj"] = o.tris()

    # ---- cockpit object = SASL panel faces (ATTR_cockpit) + every clickable part (manipulators are
    #      only legal in cockpit objects). Clickables get a 2048 atlas made of the UV regions they use.
    regions = {}
    for t, h, f, tris in clickable:
        uv = np.array([[v[6], v[7]] for tri in tris for v in tri])
        if not len(uv): continue
        r = regions.setdefault(t, [1, 1, 0, 0])
        r[0] = min(r[0], uv[:, 0].min()); r[1] = min(r[1], uv[:, 1].min())
        r[2] = max(r[2], uv[:, 0].max()); r[3] = max(r[3], uv[:, 1].max())
    # crop boxes in source pixels (1024 sources), padded
    boxes = {}
    for t, (u0, v0, u1, v1) in regions.items():
        im = Image.open(os.path.join(sobj, t)); W, H = im.size
        x0, x1 = max(0, int(u0 * W) - 6), min(W, int(math.ceil(u1 * W)) + 6)
        y0, y1 = max(0, int((1 - v1) * H) - 6), min(H, int(math.ceil((1 - v0) * H)) + 6)
        boxes[t] = (x0, y0, x1, y1, W, H)
    # shelf packing into 2048 (scale all boxes down together if they do not fit)
    def pack(scale):
        x = y = shelf = 0; pos = {}
        for t in sorted(boxes, key=lambda t: -(boxes[t][3] - boxes[t][1])):
            x0, y0, x1, y1, W, H = boxes[t]
            w = int((x1 - x0) * scale) + 2 * PAD; h = int((y1 - y0) * scale) + 2 * PAD
            if x + w > PAGE: x = 0; y += shelf; shelf = 0
            if y + h > PAGE or w > PAGE: return None
            pos[t] = (x, y, w, h); x += w; shelf = max(shelf, h)
        return pos
    scale = 1.0
    while True:
        pos = pack(scale)
        if pos: break
        scale *= 0.92
    cpage = Image.new("RGBA", (PAGE, PAGE), (0, 0, 0, 255))
    for t, (px, py, w, h) in pos.items():
        x0, y0, x1, y1, W, H = boxes[t]
        crop = Image.open(os.path.join(sobj, t)).convert("RGBA").crop((x0, y0, x1, y1)).resize((w - 2 * PAD, h - 2 * PAD), Image.LANCZOS)
        a = np.pad(np.asarray(crop), ((PAD, PAD), (PAD, PAD), (0, 0)), mode="edge")
        cpage.paste(Image.fromarray(a, "RGBA"), (px, py))
    write_dds(cpage, os.path.join(dobj, "cockpit_atlas.dds"), alpha=False)
    pbr_map(cpage, False).save(os.path.join(dobj, "cockpit_atlas_nml.png"))
    ck = Out("cockpit", "objects/cockpit_atlas.dds", None, "objects/cockpit_atlas_nml.png", [])
    # panel faces from the source cockpit object (texture is the SASL panel, UVs unchanged)
    chdr, cV, cI, cgroups = read_obj8(os.path.join(src, "il-18_cockpit.obj"))
    for header, (a, n), footer in cgroups:
        ck.add([[cV[cI[k]], cV[cI[k+1]], cV[cI[k+2]]] for k in range(a, a + n, 3)], header, footer)
    nclick = 0
    for t, h, f, tris in clickable:
        x0, y0, x1, y1, W, H = boxes[t]; px, py, w, hh = pos[t]
        for tri in tris:
            for v in tri:
                sx = (v[6] * W - x0) / (x1 - x0); sy = ((1 - v[7]) * H - y0) / (y1 - y0)
                v[6] = (px + PAD + sx * (w - 2 * PAD)) / PAGE
                v[7] = 1 - (py + PAD + sy * (hh - 2 * PAD)) / PAGE
        ck.add(tris, h, f); nclick += 1
    ck.write(os.path.join(dst, "il-18_cockpit.obj"))
    manifest["cockpit"] = dict(clickable_groups=nclick, atlas_scale=round(scale, 3), regions=len(pos))

    # ---- liveries: rebuild pages that contain a livery texture
    for lname, ldir in liveries.items():
        lout = os.path.join(dst, "liveries", lname, "objects"); os.makedirs(lout, exist_ok=True)
        have = set(os.listdir(ldir)); done = []
        for pname, pg in pages.items():
            if not any(t in have for t in pg["cells"].values()): continue
            # cells: livery texture where present, default otherwise
            tmp = Image.new("RGBA", (PAGE, PAGE), (0, 0, 0, 255))
            for (cx, cy), t in pg["cells"].items():
                p = os.path.join(ldir, t) if t in have else os.path.join(sobj, t)
                if os.path.exists(p): tmp.paste(cell_image(p), (cx * CELL, cy * CELL))
            write_dds(tmp, os.path.join(lout, pname + ".dds"), alpha=pg["family"].endswith("glass"))
            done.append(pname)
        for tk, o in tiles.items():
            if o.src_tex in have:
                write_dds(Image.open(os.path.join(ldir, o.src_tex)).convert("RGBA"), os.path.join(lout, o.tex), False)
                done.append(o.tex)
        manifest["liveries"][lname] = done

    json.dump(manifest, open(os.path.join(dst, "docs", "atlas_manifest.json"), "w"), indent=1)
    print("pages", len(pages), "objects", len(outs) + len(tiles), "tile objects", len(tiles))
    for k, v in manifest["objects"].items(): print("  ", k, v)

if __name__ == "__main__":
    main()
