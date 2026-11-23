#!/usr/bin/env python3
"""Propeller blades from the An-24RV-CE (GPLv3, LincolnCFCruz) for the Il-18.

The An-24 AV-72 blades (4 per prop, ~934 triangles each, normal-mapped, pitch-animated on
sim/flightmodel2/engines/prop_pitch_deg) are copied onto the four Il-18 hubs:
  * uniform scale = Il-18 AV-68I radius / AV-72 radius (2.25 / 1.951 m); the blade root then sits
    inside the FS9 Il-18 spinner (root r 0.37 < spinner r 0.42), as on the real aircraft;
  * blade plane placed on the FS9 Il-18 blade plane of each hub;
  * same rotation (prop_rotation_angle_deg, axis -z) and per-blade pitch rotation as the An-24;
  * hidden while X-Plane draws the prop disc (prop_is_disc = 1), exactly like the An-24.
The blade area of ext_engines.dds / _nml.png is cropped into objects/props_il18.png / props_an24_nml.png and the
blades re-painted in the Il-18 colours (BLADE_RGB); il-18_prop_disc_4.png (for the aircraft root) likewise.

The An-24 spinner and hub come along (same animation as on the An-24: spinner always shown and turning 1:1,
hub hidden with the disc), stretched to the shape of the FS9 Il-18 spinner (SPN_*). Every livery that has its
own FS9 dvigateli.png gets its own props_il18.png: the spinner tinted in that livery's FS9 spinner colour,
black blades where the FS9 livery has black blades.

usage: an24_props.py <An-24 objects dir> <FS9 build objects dir (ext_props.obj, dvigateli.png)> <out dir>
                     ["Livery name=<FS9 livery objects dir>" ...]
  out dir/objects/...                      ext_props_an24.obj, props_il18.png, props_an24_nml.png
  out dir/il-18_prop_disc_4.png
  out dir/liveries/<name>/objects/props_il18.png
"""
import math, os, sys
import numpy as np
from PIL import Image, ImageFilter

AN24_PIVOT = (-3.950295, 1.176296, 5.148197)     # left prop rotation point (ext_engines.obj)
AN24_BLADE_PIVOT_Z = 5.7287                      # pitch-rotation point z of the blades
AN24_R = 1.951
IL18_R = 2.25
HUBS = [(-9.085, 0.515, -4.939), (-4.532, 0.265, -5.797), (4.477, 0.265, -5.797), (9.009, 0.515, -4.929)]
# An-24 blade groups (TRIS start, count) and their pitch axes, from ext_engines.obj (prop 0)
BLADES = [((768, 2802), (0.0, 1.0, 0.000049)), ((3570, 2802), (1.0, 0.0, 0.0)),
          ((6372, 2802), (0.0, -1.0, -0.000049)), ((9174, 2802), (-1.0, 0.0, 0.0))]
V_CUT = 0.545
# Blade paint of the Il-18 AV-68I: dark navy blue with yellow tips (FS9 Il-18 liveries; photo of
# Il-18V HA-MOA, Aeropark Budapest). The An-24 blades are black: the dark unsaturated texels of the
# blade area (crop px x 0-940, y 180-940) are re-tinted, shading kept; yellow tips and stencils stay.
BLADE_RGB = (42, 56, 92)          # colour of a texel of the An-24 median blade brightness
BLADE_BOX = (0, 180, 940, 940)
# Texture sheet: only two areas of the An-24 sheet are used by the blades - the blades themselves and
# the ribbed blade-root strip. They are repacked 1.36x larger into a clean 2048 x 1024 sheet; the rest
# (An-24 nacelle parts) is dropped. Free for later work: x 1230-2048, y 270-1024 (px, top-down).
# island: (source box in the crop, destination top-left), px top-down
PACK_SCALE = 1.36
ISLANDS = {"blades": ((12, 186, 900, 929), (4, 4)),
           "root":   ((778, 4, 1377, 184), (1226, 4))}
FREE_FILL = {"props_il18.png": (128, 128, 128, 255), "props_an24_nml.png": None}          # blade UVs live in v >= 0.55 of the 2048 texture -> crop the top 2048 x 1024


def load(p):
    L = open(p).read().split("\n")
    V = np.array([list(map(float, l.split()[1:9])) for l in L if l.startswith("VT ")])
    I = []
    for l in L:
        if l.startswith("IDX10 ") or l.startswith("IDX "): I += list(map(int, l.split()[1:]))
    return L, V, np.array(I)


# z of the FS9 blade planes per hub (mean of the FS9 blade groups, measured once - the FS9 blades
# are no longer built)
BLADE_PLANES = {0: -4.964, 1: -5.822, 2: -5.822, 3: -4.953}
# An-24 spinner and hub (ext_engines.obj, prop 0): TRIS ranges, source boxes in the 2048 x 1024 crop
# (px top-down) and destination on the sheet (1.5x). Spinner always shown and turning 1:1 (An-24); hub hidden
# with the disc (An-24). Fitted to the Il-18 spinner of the FS9 model: radius x1.213 (0.342 -> 0.415 m at the
# nacelle), axial stretch about the blade plane x1.188 forward (nose 0.794 m ahead) and x2.416 aft (rear ring
# 0.842 m behind it); the hub (blade cuffs) x1.188 both ways.
SPN_TRIS, HUB_TRIS = (11976, 7920), (0, 768)
SPN_R = 0.415 / 0.342
SPN_FWD, SPN_AFT = 0.794 / 0.6685, 0.842 / 0.3485
SPN_ISL = {"spinner": ((14, 0, 360, 182), (1236, 276)), "hub": ((442, 21, 777, 164), (1236, 560))}
SPN_SCALE = 1.5
# FS9 spinner nose cone on dvigateli.png (1024 px): its colour tints the An-24 spinner per livery
FS9_CONE = (40, 400, 170, 470)
BLACK_BLADE_LIVERIES = {"Aeroflot Polar CCCP-75449"}     # FS9 livery paints the blades black


def repaint(im, box=BLADE_BOX, ref=None):
    a = np.asarray(im).astype(float)
    x0, y0, x1, y1 = box
    r = a[y0:y1, x0:x1, :3]
    lum = r.mean(2); sat = r.max(2) - r.min(2)
    m = (lum < 90) & (sat < 25) & (a[y0:y1, x0:x1, 3] > 40)
    if ref is None: ref = float(np.median(lum[m]))
    k = lum / ref
    w = np.clip((75 - lum) / 30, 0, 1)            # full tint on the dark paint, none on light texels
    for c in range(3):
        ch = r[:, :, c]
        ch[m] = np.clip(ch[m] + w[m] * (k[m] * BLADE_RGB[c] - ch[m]), 0, 255)
    a[y0:y1, x0:x1, :3] = r
    return Image.fromarray(a.round().astype(np.uint8), "RGBA")


def island_of(cx, cy):
    return "root" if cy < 180 and cx > 700 else "blades"


def repack_uv(verts):
    """Move the UVs of each triangle into its island on the new sheet."""
    out = []
    for t in range(0, len(verts), 3):
        tri = verts[t:t + 3]
        cx = sum(v[6] for v in tri) / 3 * 2048; cy = sum(1 - v[7] for v in tri) / 3 * 1024
        (x0, y0, _, _), (dx, dy) = ISLANDS[island_of(cx, cy)]
        for v in tri:
            x = (v[6] * 2048 - x0) * PACK_SCALE + dx
            y = ((1 - v[7]) * 1024 - y0) * PACK_SCALE + dy
            out.append(v[:6] + (x / 2048, 1 - y / 1024))
    return out


def repack_img(im, fill):
    a = np.asarray(im)
    if fill is None:                                   # normal map: neutral value of the blade paint
        x0, y0, x1, y1 = ISLANDS["blades"][0]
        fill = tuple(int(c) for c in np.median(a[y0:y1, x0:x1].reshape(-1, 4), axis=0))
    out = Image.new("RGBA", (2048, 1024), fill)
    for (x0, y0, x1, y1), (dx, dy) in ISLANDS.values():
        part = im.crop((x0, y0, x1, y1))
        part = part.resize((round((x1 - x0) * PACK_SCALE), round((y1 - y0) * PACK_SCALE)), Image.LANCZOS)
        out.paste(part, (dx, dy))
    return out


def an24_spinner(V, I, piv, tris, axial_aft):
    """An-24 spinner / hub vertices in the Il-18 prop frame (rotation point at the origin), UVs on the sheet."""
    a, b = tris
    k = IL18_R / AN24_R
    bz = (AN24_BLADE_PIVOT_Z - AN24_PIVOT[2])                 # An-24 blade plane (local)
    out = []
    for vi in I[a:a + b]:
        v = V[vi]
        p = v[:3] - piv
        zr = p[2] - bz
        fz = SPN_FWD if zr < 0 else axial_aft
        x, y, z = p[0] * SPN_R, p[1] * SPN_R, bz * k + zr * fz
        n = np.array([v[3] / SPN_R, v[4] / SPN_R, v[5] / fz]); n /= (np.linalg.norm(n) or 1)
        cx = v[6] * 2048; cy = (1 - v[7]) * 2048                # crop px (top 1024 rows of the 2048 sheet)
        isl = "spinner" if tris == SPN_TRIS else "hub"
        (x0, y0, _, _), (dx, dy) = SPN_ISL[isl]
        u = ((cx - x0) * SPN_SCALE + dx) / 2048; w = 1 - ((cy - y0) * SPN_SCALE + dy) / 1024
        out.append((x, y, z, n[0], n[1], n[2], u, w))
    return out


def paste_an24_spinner(sheet, src, tint=None):
    """An-24 spinner / hub texels onto the sheet; tint (RGB) recolours the spinner keeping its shading."""
    for name, ((x0, y0, x1, y1), (dx, dy)) in SPN_ISL.items():
        part = src.crop((x0, y0, x1, y1)).resize((round((x1 - x0) * SPN_SCALE), round((y1 - y0) * SPN_SCALE)), Image.LANCZOS)
        if tint is not None and name == "spinner":
            a = np.asarray(part).astype(float)
            lum = a[..., :3].mean(2); ref = np.percentile(lum, 70)
            # the An-24 spinner is dark grey behind the blades (0.25 m there, 0.6 m once stretched to the
            # Il-18 spinner): the Il-18 spinner is one colour -> keep only the light shading
            lum = np.maximum(lum, 0.92 * ref)
            for c in range(3): a[..., c] = np.clip(lum / ref * tint[c], 0, 255)
            part = Image.fromarray(a.round().astype(np.uint8), "RGBA")
        sheet.paste(part, (dx, dy))
    return sheet


def livery_tint(dvig):
    """Colour of the FS9 spinner of a livery (median of its nose cone)."""
    im = Image.open(dvig).convert("RGB")
    if im.size != (1024, 1024): im = im.resize((1024, 1024), Image.LANCZOS)
    a = np.asarray(im.crop(FS9_CONE)).reshape(-1, 3)
    return tuple(float(c) for c in np.median(a, axis=0))


def main():
    andir, fsdir, outdir = sys.argv[1:4]
    liveries = dict(a.split("=", 1) for a in sys.argv[4:])
    L, V, I = load(os.path.join(andir, "ext_engines.obj"))
    k = IL18_R / AN24_R
    piv = np.array(AN24_PIVOT)
    blade_off = AN24_BLADE_PIVOT_Z - AN24_PIVOT[2]           # blade plane behind the An-24 rotation point
    verts, lines = [], []
    for e, hub in enumerate(HUBS):
        hx, hy, hz = hub
        zp = BLADE_PLANES.get(e, hz)                         # FS9 blade plane
        # rotation point of the Il-18 prop: blade plane minus the scaled An-24 offset
        rz = zp - blade_off * k
        lines += ["ANIM_begin",
                  "ANIM_hide 1 1 sim/flightmodel2/engines/prop_is_disc[%d]" % e,
                  "ANIM_trans %.5f %.5f %.5f %.5f %.5f %.5f 0 0 none" % (hx, hy, rz, hx, hy, rz),
                  "ANIM_rotate -0.000026 0.000000 -1.000000 0 -1 0 1 sim/flightmodel2/engines/prop_rotation_angle_deg[%d]" % e]
        for (a, b), ax in BLADES:
            idx = I[a:a + b]
            base = len(verts)
            bv = []
            for vi in idx:
                v = V[vi]
                p = (v[:3] - piv) * k                        # local, scaled, rotation point at origin
                u_, v_ = v[6], 1 - (1 - v[7]) * 2.0          # remap into the 2048 x 1024 crop
                bv.append((p[0], p[1], p[2], v[3], v[4], v[5], u_, v_))
            verts += repack_uv(bv)
            bz = blade_off * k
            lines += ["ANIM_begin",
                      "ANIM_trans 0 0 %.5f 0 0 %.5f 0 0 none" % (bz, bz),
                      "ANIM_rotate %.6f %.6f %.6f 0 1 -5 -4 sim/flightmodel2/engines/prop_pitch_deg[%d]" % (ax + (e,)),
                      "ANIM_trans 0 0 %.5f 0 0 %.5f 0 0 none" % (-bz, -bz),
                      "TRIS %d %d" % (base, len(idx)),
                      "ANIM_end"]
        lines.append("ANIM_end")
    # An-24 spinner (always shown, turning 1:1) and hub (hidden with the disc), fitted to the Il-18 spinner
    spn = an24_spinner(V, I, piv, SPN_TRIS, SPN_AFT)
    hub = an24_spinner(V, I, piv, HUB_TRIS, SPN_FWD)
    for e, (hx, hy, hz) in enumerate(HUBS):
        rz = BLADE_PLANES.get(e, hz) - blade_off * k
        for vs, hide in ((spn, False), (hub, True)):
            lines += ["ANIM_begin"] + (["ANIM_hide 1 1 sim/flightmodel2/engines/prop_is_disc[%d]" % e] if hide else []) + [
                      "ANIM_trans %.5f %.5f %.5f %.5f %.5f %.5f 0 0 none" % (hx, hy, rz, hx, hy, rz),
                      "ANIM_rotate -0.000026 0.000000 -1.000000 0 -1 0 1 sim/flightmodel2/engines/prop_rotation_angle_deg[%d]" % e,
                      "TRIS %d %d" % (len(verts), len(vs)), "ANIM_end"]
            verts += vs
    od = os.path.join(outdir, "objects"); os.makedirs(od, exist_ok=True)
    o = ["I", "800", "OBJ", "", "TEXTURE props_il18.png", "TEXTURE_NORMAL props_an24_nml.png", "NORMAL_METALNESS",
         "GLOBAL_specular 1.0", "", "POINT_COUNTS %d 0 0 %d" % (len(verts), len(verts))]
    o += ["VT %.5f %.5f %.5f %.4f %.4f %.4f %.5f %.5f" % t for t in verts]
    n = len(verts)
    for i in range(0, n - n % 10, 10): o.append("IDX10 " + " ".join(map(str, range(i, i + 10))))
    for i in range(n - n % 10, n): o.append("IDX %d" % i)
    o += [""] + lines
    open(os.path.join(od, "ext_props_an24.obj"), "w", newline="\n").write("\n".join(o) + "\n")
    crop = lambda f: Image.open(os.path.join(andir, f)).convert("RGBA").crop((0, 0, 2048, 1024))
    nml = crop("ext_engines_nml.png")
    paste_an24_spinner(repack_img(nml, None), nml).save(os.path.join(od, "props_an24_nml.png"), optimize=True)
    alb = crop("ext_engines.dds")
    blue = paste_an24_spinner(repack_img(repaint(alb), FREE_FILL["props_il18.png"]), alb, livery_tint(os.path.join(fsdir, "dvigateli.png")))
    blue.save(os.path.join(od, "props_il18.png"), optimize=True)
    for name, ldir in sorted(liveries.items()):
        dv = os.path.join(ldir, "dvigateli.png")
        if not os.path.exists(dv): continue                  # livery without own engine texture: default sheet
        ld = os.path.join(outdir, "liveries", name, "objects"); os.makedirs(ld, exist_ok=True)
        base = repack_img(alb if name in BLACK_BLADE_LIVERIES else repaint(alb), FREE_FILL["props_il18.png"])
        paste_an24_spinner(base, alb, livery_tint(dv)).save(os.path.join(ld, "props_il18.png"), optimize=True)
    # prop disc (X-Plane draws it at RPM): the An-24 disc, dark parts re-tinted the same way
    disc = Image.open(os.path.join(os.path.dirname(os.path.abspath(andir)), "an-24rv_prop_disc_4.png")).convert("RGBA")
    repaint(disc, (0, 0) + disc.size, ref=41.0).save(os.path.join(outdir, "il-18_prop_disc_4.png"), optimize=True)
    print("verts", n, "liveries", sorted(os.listdir(os.path.join(outdir, "liveries"))) if liveries else [])


if __name__ == "__main__":
    main()
