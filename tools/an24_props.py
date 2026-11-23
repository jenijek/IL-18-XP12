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

usage: an24_props.py <An-24 objects dir> <Il-18 ext_props.obj (FS9 build, for the blade planes)> <out objects dir>
"""
import math, os, sys
import numpy as np
from PIL import Image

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


def blade_planes(fs_props):
    """z of the FS9 blades per hub: slow (not-disc) groups of ~158 triangles."""
    L, V, I = load(fs_props)
    out = {}
    for l in L:
        if l.startswith("TRIS "):
            a, b = map(int, l.split()[1:3])
            if 140 <= b // 3 <= 180:
                P = V[I[a:a + b]][:, :3]
                k = min(range(4), key=lambda i: abs(HUBS[i][0] - P[:, 0].mean()))
                out.setdefault(k, []).append(P[:, 2].mean())
    return {k: float(np.mean(v)) for k, v in out.items()}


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


def main():
    andir, fs_props, outdir = sys.argv[1:4]
    L, V, I = load(os.path.join(andir, "ext_engines.obj"))
    planes = blade_planes(fs_props)
    k = IL18_R / AN24_R
    piv = np.array(AN24_PIVOT)
    blade_off = AN24_BLADE_PIVOT_Z - AN24_PIVOT[2]           # blade plane behind the An-24 rotation point
    verts, lines = [], []
    for e, hub in enumerate(HUBS):
        hx, hy, hz = hub
        zp = planes.get(e, hz)                               # FS9 blade plane
        # rotation point of the Il-18 prop: blade plane minus the scaled An-24 offset
        rz = zp - blade_off * k
        lines += ["ANIM_begin",
                  "ANIM_hide 1 1 sim/flightmodel2/engines/prop_is_disc[%d]" % e,
                  "ANIM_trans %.5f %.5f %.5f %.5f %.5f %.5f 0 0 none" % (hx, hy, rz, hx, hy, rz),
                  "ANIM_rotate -0.000026 0.000000 -1.000000 0 -1 0 1 sim/flightmodel2/engines/prop_rotation_angle_deg[%d]" % e]
        for (a, b), ax in BLADES:
            idx = I[a:a + b]
            base = len(verts)
            for vi in idx:
                v = V[vi]
                p = (v[:3] - piv) * k                        # local, scaled, rotation point at origin
                u_, v_ = v[6], 1 - (1 - v[7]) * 2.0          # remap into the 2048 x 1024 crop
                verts.append((p[0], p[1], p[2], v[3], v[4], v[5], u_, v_))
            bz = blade_off * k
            lines += ["ANIM_begin",
                      "ANIM_trans 0 0 %.5f 0 0 %.5f 0 0 none" % (bz, bz),
                      "ANIM_rotate %.6f %.6f %.6f 0 1 -5 -4 sim/flightmodel2/engines/prop_pitch_deg[%d]" % (ax + (e,)),
                      "ANIM_trans 0 0 %.5f 0 0 %.5f 0 0 none" % (-bz, -bz),
                      "TRIS %d %d" % (base, len(idx)),
                      "ANIM_end"]
        lines.append("ANIM_end")
    os.makedirs(outdir, exist_ok=True)
    verts = repack_uv(verts)
    o = ["I", "800", "OBJ", "", "TEXTURE props_il18.png", "TEXTURE_NORMAL props_an24_nml.png", "NORMAL_METALNESS",
         "GLOBAL_specular 1.0", "", "POINT_COUNTS %d 0 0 %d" % (len(verts), len(verts))]
    o += ["VT %.5f %.5f %.5f %.4f %.4f %.4f %.5f %.5f" % t for t in verts]
    n = len(verts)
    for i in range(0, n - n % 10, 10): o.append("IDX10 " + " ".join(map(str, range(i, i + 10))))
    for i in range(n - n % 10, n): o.append("IDX %d" % i)
    o += [""] + lines
    open(os.path.join(outdir, "ext_props_an24.obj"), "w", newline="\n").write("\n".join(o) + "\n")
    for src, dst in (("ext_engines.dds", "props_il18.png"), ("ext_engines_nml.png", "props_an24_nml.png")):
        im = Image.open(os.path.join(andir, src)).convert("RGBA")
        im = im.crop((0, 0, 2048, 1024))
        if dst == "props_il18.png": im = repaint(im)
        im = repack_img(im, FREE_FILL[dst])
        im.save(os.path.join(outdir, dst), optimize=True)
    # prop disc (X-Plane draws it at RPM): the An-24 disc, dark parts re-tinted the same way
    disc = Image.open(os.path.join(os.path.dirname(os.path.abspath(andir)), "an-24rv_prop_disc_4.png")).convert("RGBA")
    repaint(disc, (0, 0) + disc.size, ref=41.0).save(os.path.join(outdir, "il-18_prop_disc_4.png"), optimize=True)   # -> aircraft root
    print("blade planes (z):", {k_: round(v, 3) for k_, v in planes.items()}, "verts", n)


if __name__ == "__main__":
    main()
