#!/usr/bin/env python3
"""Measure aircraft geometry from OBJ8 exterior objects by slicing triangles with planes.

Usage: measure_model.py objects_dir out.json
Writes fuselage cross-sections, wing / h-stab / fin planforms and nacelle sections (metres,
X-Plane axes: x right, y up, z aft) for make_acf.py.
"""
import sys, os, glob, json, math
import numpy as np

def load_tris(files):
    T = []
    for p in files:
        V = []; I = []; tris = []
        for l in open(p):
            s = l.split()
            if not s: continue
            if s[0] == "VT": V.append([float(x) for x in s[1:4]])
            elif s[0] in ("IDX10", "IDX"): I += map(int, s[1:])
            elif s[0] == "TRIS": tris.append((int(s[1]), int(s[2])))
        V = np.array(V)
        for a, n in tris:
            idx = np.array(I[a:a+n]).reshape(-1, 3)
            T.append(V[idx])
    return np.concatenate(T)

def slice_pts(T, axis, val):
    """Intersection points of triangles T (N,3,3) with plane coord[axis] == val."""
    d = T[:, :, axis] - val
    pts = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        m = (d[:, i] * d[:, j]) < 0
        t = (d[m, i] / (d[m, i] - d[m, j]))[:, None]
        pts.append(T[m, i] + (T[m, j] - T[m, i]) * t)
    return np.concatenate(pts) if pts else np.zeros((0, 3))

def section(T, axis, val, center, angs, sel=None):
    """Polar radius profile around 'center' (2 coords of the other axes) in the slicing plane."""
    P = slice_pts(T, axis, val)
    if sel is not None and len(P): P = P[sel(P)]
    if len(P) < 6: return None
    o = [k for k in range(3) if k != axis]
    dx = P[:, o[0]] - center[0]; dy = P[:, o[1]] - center[1]
    a = np.degrees(np.arctan2(dx, dy)) % 360          # 0 = up (+y), 90 = right (+x)
    r = np.hypot(dx, dy)
    out = []
    for ang in angs:
        da = np.abs((a - ang + 180) % 360 - 180)
        m = da < 12
        out.append(float(r[m].max()) if m.any() else None)
    # fill gaps by neighbours
    for i, v in enumerate(out):
        if v is None:
            nb = [out[(i + k) % len(out)] for k in (-1, 1, -2, 2) if out[(i + k) % len(out)] is not None]
            out[i] = nb[0] if nb else 0.0
    return out

def chord(T, axis, val, sel):
    P = slice_pts(T, axis, val)
    if len(P): P = P[sel(P)]
    if len(P) < 4: return None
    return dict(le=float(P[:, 2].min()), te=float(P[:, 2].max()), y=float(np.median(P[:, 1])), x=float(np.median(P[:, 0])))

def main():
    od, out = sys.argv[1], sys.argv[2]
    files = [p for p in glob.glob(os.path.join(od, "ext_*.obj"))
             if not any(k in os.path.basename(p) for k in ("props", "gears", "glass"))]
    T = load_tris(files)
    zmin, zmax = float(T[:, :, 2].min()), float(T[:, :, 2].max())
    R = dict(z_nose=zmin, z_tail=zmax)
    # fuselage: 18 points around, 13 stations (nose & tail are points)
    angs = [k * 20.0 for k in range(18)]
    fus = []
    zs = np.linspace(zmin, zmax, 13)
    for i, z in enumerate(zs):
        if i in (0, 12):
            P = slice_pts(T, 2, z + (0.03 if i == 0 else -0.03))
            P = P[np.abs(P[:, 0]) < 1.0] if len(P) else P
            yc = float(np.median(P[:, 1])) if len(P) else 0.5
            fus.append(dict(z=float(z), yc=yc, r=[0.0] * 18)); continue
        sel = lambda P: (np.abs(P[:, 0]) < 2.0) & (P[:, 1] < 2.7) & (P[:, 1] > -2.0)
        P = slice_pts(T, 2, z); P = P[sel(P)]
        yc = float((P[:, 1].max() + P[:, 1].min()) / 2) if len(P) else 0.5
        fus.append(dict(z=float(z), yc=yc, r=section(T, 2, z, (0.0, yc), angs, sel)))
    R["fuselage"] = fus
    # wing planform (slices at constant x)
    wsel = lambda P: (P[:, 2] > -6) & (P[:, 2] < 6) & (np.abs(P[:, 1]) < 1.3)
    R["wing"] = [dict(span=float(x), **c) for x in np.linspace(1.9, 18.7, 18) for c in [chord(T, 0, x, wsel)] if c]
    hsel = lambda P: (P[:, 2] > 12) & (P[:, 1] > 0.4) & (P[:, 1] < 3.5)
    R["hstab"] = [dict(span=float(x), **c) for x in np.linspace(0.7, 5.8, 10) for c in [chord(T, 0, x, hsel)] if c]
    fsel = lambda P: (np.abs(P[:, 0]) < 0.6) & (P[:, 2] > 5)
    R["fin"] = [dict(h=float(y), **c) for y in np.linspace(2.5, 7.8, 10) for c in [chord(T, 1, y, fsel)] if c]
    json.dump(R, open(out, "w"), indent=1)
    for k in ("wing", "hstab", "fin"):
        print(k); [print("  ", {a: round(b, 2) for a, b in d.items()}) for d in R[k]]
    print("fuselage"); [print("  ", round(f["z"], 2), round(f["yc"], 2), [round(v, 2) for v in f["r"]][::3]) for f in fus]

if __name__ == "__main__":
    main()
