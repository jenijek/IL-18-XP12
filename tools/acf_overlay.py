#!/usr/bin/env python3
"""Overlay acf geometry (wings, bodies, gear, engines) on the model silhouette: top + side views."""
import sys, re, glob, math
import numpy as np
from PIL import Image, ImageDraw
acf, objdir, out = sys.argv[1:4]
FT = 3.28084
P = {}
for l in open(acf, encoding="latin1"):
    if l.startswith("P "):
        k, _, v = l[2:].rstrip("\n").partition(" "); P[k] = v
f = lambda k: float(P[k]) / FT
V = []
for p in glob.glob(objdir + "/ext_part*.obj"):
    for l in open(p):
        if l.startswith("VT"): V.append([float(x) for x in l.split()[1:4]])
V = np.array(V)
W, H = 1400, 900
img = Image.new("RGB", (W, H), (25, 25, 30)); d = ImageDraw.Draw(img)
def tv(x, z): return (W / 2 + x * 18, 40 + (z + 17) * 18)           # top view (left half of picture)
def sv(z, y): return (W * 0.73 + 0 + (z) * 11.5, H - 120 - y * 40)  # side view, z right
for x, y, z in V[::3]:
    d.point(tv(x, z), (120, 120, 120)); 
    px, py = sv(z, y); d.point((px, py), (120, 120, 120))
def wing(i, col):
    if "_wing/%d/_semilen_SEG" % i not in P: return
    x, y, z = f("_wing/%d/_part_x" % i), f("_wing/%d/_part_y" % i), f("_wing/%d/_part_z" % i)
    cr, ct, L = f("_wing/%d/_Croot" % i), f("_wing/%d/_Ctip" % i), f("_wing/%d/_semilen_SEG" % i)
    sw, dh = math.radians(float(P["_wing/%d/_sweep_design" % i])), math.radians(float(P["_wing/%d/_dihed_design" % i]))
    sgn = -1 if x < 0 else 1
    if abs(float(P["_wing/%d/_dihed_design" % i])) > 80:         # vertical surface: side view
        qz0 = z + .25 * cr; qz1 = qz0 + L * math.tan(sw)
        pts = [(z, y), (qz1 - .25 * ct, y + L), (qz1 + .75 * ct, y + L), (z + cr, y)]
        d.polygon([sv(a, b) for a, b in pts], outline=col); return
    dx = L * math.cos(dh); qz0 = z + .25 * cr; qz1 = qz0 + dx * math.tan(sw)
    pts = [(x, z), (x + sgn * dx, qz1 - .25 * ct), (x + sgn * dx, qz1 + .75 * ct), (x, z + cr)]
    d.polygon([tv(a, b) for a, b in pts], outline=col)
for i in range(0, 6): wing(i, (80, 200, 255))
for i in (8, 9): wing(i, (80, 255, 120))
for i in (12, 13, 17, 18): wing(i, (255, 160, 60))
wing(10, (80, 255, 120)); wing(19, (255, 160, 60))
for b in (0, 21, 22, 23, 24):
    pre = "_body/%d/" % b
    if pre + "_part_z" not in P: continue
    px, py, pz = f(pre + "_part_x"), f(pre + "_part_y"), f(pre + "_part_z")
    s = int(P[pre + "_s_dim"])
    for st in range(s):
        pts = [(px + f(pre + "_geo_xyz/%d,%d,0" % (st, r)), py + f(pre + "_geo_xyz/%d,%d,1" % (st, r)), pz + f(pre + "_geo_xyz/%d,%d,2" % (st, r))) for r in range(18)]
        xs = [q[0] for q in pts]; ys = [q[1] for q in pts]; z = pts[0][2]
        d.line([tv(min(xs), z), tv(max(xs), z)], fill=(255, 80, 200))
        d.line([sv(z, min(ys)), sv(z, max(ys))], fill=(255, 80, 200))
for g in range(3):
    x, y, z = f("_gear/%d/_gear_x" % g), f("_gear/%d/_gear_y" % g), f("_gear/%d/_gear_z" % g)
    leg, r = f("_gear/%d/_leg_len" % g), f("_gear/%d/_tire_radius" % g)
    d.ellipse([tv(x, z)[0] - 5, tv(x, z)[1] - 5, tv(x, z)[0] + 5, tv(x, z)[1] + 5], outline=(255, 255, 0))
    d.line([sv(z, y), sv(z, y - leg)], fill=(255, 255, 0), width=2)
    c = sv(z, y - leg); d.ellipse([c[0] - r * 11.5, c[1] - r * 40, c[0] + r * 11.5, c[1] + r * 40], outline=(255, 255, 0))
for e in range(4):
    x, y, z = f("_engn/%d/_part_x" % e), f("_engn/%d/_part_y" % e), f("_engn/%d/_part_z" % e)
    R = f("_blad/%d/_semilen_SEG" % e)
    d.line([tv(x - R, z), tv(x + R, z)], fill=(255, 60, 60), width=2)
    c = sv(z, y); d.line([(c[0], c[1] - R * 40), (c[0], c[1] + R * 40)], fill=(255, 60, 60), width=2)
cg = f("acf/_cgZ"); d.line([tv(-2, cg), tv(2, cg)], fill=(255, 255, 255), width=3)
d.text((10, 10), "acf over model: blue wing, green stab/fin, orange controls, magenta bodies, yellow gear, red props, white CG", fill=(230, 230, 230))
img.save(out)
