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

The FS9 Il-18 spinners and hubs (build_xp_objects.py -> ext_props.obj, texture dvigateli.png) are moved into
the same object and onto the free part of the same sheet, 2x larger (sharpened), so a propeller is one
object and one texture. Every livery that has its own dvigateli.png gets its own props_il18.png
(spinner paint of that livery; black blades where the FS9 livery has black blades).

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
# FS9 spinner/hub islands on dvigateli.png (1024 px, top-down): source box, destination top-left on the sheet
SPIN_SCALE = 2.0
SPIN_ISLANDS = [((29, 110, 179, 482), (1236, 272)),     # spinner + hub, stopped prop
                ((221, 122, 385, 479), (1544, 278)),    # spinner, turning prop (shown with the X-Plane disc)
                ((596, 787, 664, 857), (1880, 272)),    # spinner nose caps
                ((680, 789, 715, 840), (1880, 420))]
# Turning spinner (shown with the X-Plane disc): its texture is replaced by the angular average of the same
# spinner texture - a function of (distance from the axis, axial position) only, so the spinner looks like a
# fast-turning body at any frame rate (the FS9 texture details "crawled" slowly: stroboscopic effect of a
# 1100 rpm spinner at 30 fps). It still turns 1:1 with the blades, like the An-24 spinner.
BLUR_PATCH = (2020, 530, 24, 490)      # px on the sheet (x, y top-down, w, h): r across, axial position down
BLUR_R, BLUR_L = 0.43, 1.65            # m: max radius, length of the spinner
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


def fs9_spinners(fs_props):
    """FS9 spinner/hub groups: (header lines, footer lines, vertices) with UVs moved onto the sheet."""
    L = open(fs_props).read().split("\n")
    V = np.array([list(map(float, l.split()[1:9])) for l in L if l.startswith("VT ")])
    I = []
    for l in L:
        if l.startswith("IDX10 ") or l.startswith("IDX "): I += list(map(int, l.split()[1:]))
    out, hdr = [], []
    for l in L:
        if l.startswith("ANIM_begin"): hdr = [l]
        elif l.startswith("ANIM_") and l != "ANIM_end" and hdr: hdr.append(l)
        elif l.startswith("TRIS "):
            a, b = map(int, l.split()[1:3])
            vs = []
            for t in range(a, a + b, 3):
                tri = [V[I[t + q]] for q in range(3)]
                cx = sum(v[6] for v in tri) / 3 * 1024; cy = sum(1 - v[7] for v in tri) / 3 * 1024
                (x0, y0, x1, y1), (dx, dy) = next(isl for isl in SPIN_ISLANDS
                                                  if isl[0][0] <= cx <= isl[0][2] and isl[0][1] <= cy <= isl[0][3])
                for v in tri:
                    x = (v[6] * 1024 - x0) * SPIN_SCALE + dx; y = ((1 - v[7]) * 1024 - y0) * SPIN_SCALE + dy
                    vs.append(tuple(v[:6]) + (x / 2048, 1 - y / 1024))
            out.append((hdr, vs)); hdr = []
    return out


def blur_uv(groups):
    """Move the UVs of the turning-spinner groups onto the angular-average patch; returns a sampler spec."""
    x0, y0, w, h = BLUR_PATCH
    spec = []
    for hdr, vs in groups:
        if not any("ANIM_show 1 1" in l for l in hdr): continue
        hx, hy = min(((h_[0], h_[1]) for h_ in HUBS), key=lambda c: abs(c[0] - vs[0][0]))
        zmax = max(v[2] for v in vs)
        out = []
        for v in vs:
            r = math.hypot(v[0] - hx, v[1] - hy); dz = v[2] - zmax
            px = x0 + 0.5 + min(r / BLUR_R, 1) * (w - 1); py = y0 + 0.5 + min(max((dz + BLUR_L) / BLUR_L, 0), 1) * (h - 1)
            out.append(v[:6] + (px / 2048, 1 - py / 1024))
        if not spec: spec = [(list(vs), hx, hy, zmax)]     # one engine is enough to measure the paint (old UVs)
        vs[:] = out
    return spec


def paint_blur(sheet, spec):
    """Angular average of the turning-spinner paint into BLUR_PATCH."""
    from scipy import ndimage
    x0, y0, w, h = BLUR_PATCH
    a = np.asarray(sheet).astype(float)
    acc = np.zeros((h, w, 4)); n = np.zeros((h, w))
    vs, hx, hy, zmax = spec[0]
    g = [(i / 7, j / 7) for i in range(8) for j in range(8 - i)]
    for t in range(0, len(vs), 3):
        tri = np.array(vs[t:t + 3])
        for b1, b2 in g:
            q = tri[0] * (1 - b1 - b2) + tri[1] * b1 + tri[2] * b2
            r = math.hypot(q[0] - hx, q[1] - hy); dz = q[2] - zmax
            sx = int(q[6] * 2048); sy = int((1 - q[7]) * 1024)
            if not (0 <= sx < 2048 and 0 <= sy < 1024): continue
            px = int(round(min(r / BLUR_R, 1) * (w - 1))); py = int(round(min(max((dz + BLUR_L) / BLUR_L, 0), 1) * (h - 1)))
            acc[py, px] += a[sy, sx]; n[py, px] += 1
    have = n > 0
    acc[have] /= n[have][:, None]
    _, (iy, ix) = ndimage.distance_transform_edt(~have, return_indices=True)
    acc = acc[iy, ix]
    acc = ndimage.uniform_filter(acc, size=(3, 1, 1))     # smooth along the axis only
    acc[..., 3] = 255
    a[y0:y0 + h, x0:x0 + w] = acc
    return Image.fromarray(a.round().astype(np.uint8), "RGBA")


def paste_spinners(sheet, dvig):
    src = Image.open(dvig).convert("RGBA")
    if src.size != (1024, 1024): src = src.resize((1024, 1024), Image.LANCZOS)
    for (x0, y0, x1, y1), (dx, dy) in SPIN_ISLANDS:
        part = src.crop((x0, y0, x1, y1))
        part = part.resize((round((x1 - x0) * SPIN_SCALE), round((y1 - y0) * SPIN_SCALE)), Image.LANCZOS)
        part = part.filter(ImageFilter.UnsharpMask(radius=1.6, percent=70, threshold=2))
        part.putalpha(255)
        sheet.paste(part, (dx, dy))
    return sheet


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
    # FS9 spinners and hubs, with their own FS9 animation (rotation, shown/hidden with the disc)
    spin = fs9_spinners(os.path.join(fsdir, "ext_props.obj"))
    blur_spec = blur_uv(spin)                                # turning spinner -> angular-average patch
    for hdr, vs in spin:
        lines += hdr + ["TRIS %d %d" % (len(verts), len(vs)), "ANIM_end"]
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
    repack_img(crop("ext_engines_nml.png"), None).save(os.path.join(od, "props_an24_nml.png"), optimize=True)
    blue = repack_img(repaint(crop("ext_engines.dds")), FREE_FILL["props_il18.png"])
    black = repack_img(crop("ext_engines.dds"), FREE_FILL["props_il18.png"])
    paint_blur(paste_spinners(blue.copy(), os.path.join(fsdir, "dvigateli.png")), blur_spec).save(os.path.join(od, "props_il18.png"), optimize=True)
    for name, ldir in sorted(liveries.items()):
        dv = os.path.join(ldir, "dvigateli.png")
        if not os.path.exists(dv): continue                  # livery without own engine texture: default sheet
        ld = os.path.join(outdir, "liveries", name, "objects"); os.makedirs(ld, exist_ok=True)
        base = black if name in BLACK_BLADE_LIVERIES else blue
        paint_blur(paste_spinners(base.copy(), dv), blur_spec).save(os.path.join(ld, "props_il18.png"), optimize=True)
    # prop disc (X-Plane draws it at RPM): the An-24 disc, dark parts re-tinted the same way
    disc = Image.open(os.path.join(os.path.dirname(os.path.abspath(andir)), "an-24rv_prop_disc_4.png")).convert("RGBA")
    repaint(disc, (0, 0) + disc.size, ref=41.0).save(os.path.join(outdir, "il-18_prop_disc_4.png"), optimize=True)
    print("verts", n, "liveries", sorted(os.listdir(os.path.join(outdir, "liveries"))) if liveries else [])


if __name__ == "__main__":
    main()
