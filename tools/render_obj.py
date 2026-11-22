#!/usr/bin/env python3
"""Tiny software renderer for checking extracted OBJ files (textured, z-buffered).

Usage: render_obj.py model.obj texdir out.png view [W H] [filter_substring]
view: side | top | front | persp:<eye x,y,z>:<target x,y,z>:<fov>
"""
import sys, os, math
import numpy as np
from PIL import Image

def load_obj(p, filt=None):
    V, T, N = [], [], []; faces = []; mtl = None; mats = {}; grp = ""
    base = os.path.dirname(p)
    for line in open(p):
        if line.startswith("v "): V.append([float(x) for x in line.split()[1:4]])
        elif line.startswith("vt "): T.append([float(x) for x in line.split()[1:3]])
        elif line.startswith("vn "): N.append([float(x) for x in line.split()[1:4]])
        elif line.startswith("usemtl"): mtl = line.split(None, 1)[1].strip()
        elif line.startswith("g "): grp = line.split(None, 1)[1].strip()
        elif line.startswith("mtllib"):
            cur = None
            for l2 in open(os.path.join(base, line.split(None, 1)[1].strip())):
                if l2.startswith("newmtl"): cur = l2.split(None, 1)[1].strip(); mats[cur] = {}
                elif l2.startswith("map_Kd"): mats[cur]["tex"] = l2.split(None, 1)[1].strip()
                elif l2.startswith("Kd"): mats[cur]["kd"] = [float(x) for x in l2.split()[1:4]]
        elif line.startswith("f "):
            if filt and filt not in (grp + " " + (mtl or "")): continue
            idx = [tuple(int(a) - 1 for a in t.split("/")) for t in line.split()[1:4]]
            faces.append((idx, mtl))
    return np.array(V), np.array(T), np.array(N), faces, mats

def main():
    objp, texdir, out, view = sys.argv[1:5]
    W = int(sys.argv[5]) if len(sys.argv) > 5 else 1400
    H = int(sys.argv[6]) if len(sys.argv) > 6 else 800
    filt = sys.argv[7] if len(sys.argv) > 7 else None
    V, T, N, faces, mats = load_obj(objp, filt)
    if view.startswith("persp"):
        _, e, t, fov = view.split(":")
        eye = np.array([float(x) for x in e.split(",")]); tgt = np.array([float(x) for x in t.split(",")])
        f = tgt - eye; f /= np.linalg.norm(f); up = np.array([0, 1, 0.0])
        r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f)
        P = V - eye; x = P @ r; y = P @ u; z = P @ f
        foc = (W / 2) / math.tan(math.radians(float(fov)) / 2)
        z = np.where(z < 0.05, 0.05, z)
        sx = W / 2 + foc * x / z; sy = H / 2 - foc * y / z; depth = z
        light = -f
    else:
        if view == "side":  a, b, c = -V[:, 2], V[:, 1], V[:, 0]; light = np.array([1, .5, .2])   # look from right(+x)? nose to left
        elif view == "top": a, b, c = -V[:, 2], -V[:, 0], -V[:, 1]; light = np.array([0, 1, 0.2])
        else:               a, b, c = V[:, 0], V[:, 1], V[:, 2]; light = np.array([0.3, .5, -1])
        span = max(a.max() - a.min(), (b.max() - b.min()) * W / H) * 1.05
        sc = W / span; cx = (a.max() + a.min()) / 2; cy = (b.max() + b.min()) / 2
        sx = W / 2 + (a - cx) * sc; sy = H / 2 - (b - cy) * sc; depth = c - c.min() + 1
        if view == "side": depth = -V[:, 0] - (-V[:, 0]).min() + 1
    light = light / np.linalg.norm(light)
    img = np.full((H, W, 3), 60, np.float32); zb = np.full((H, W), np.inf, np.float32)
    texcache = {}
    def tex(m):
        if m not in texcache:
            tp = mats.get(m, {}).get("tex")
            im = None
            if tp:
                nm = os.path.splitext(os.path.basename(tp))[0].lower().replace(" ", "_") + ".png"
                fp = os.path.join(texdir, nm)
                if os.path.exists(fp): im = np.asarray(Image.open(fp).convert("RGBA"), np.float32)
            texcache[m] = im
        return texcache[m]
    for idx, m in faces:
        vi = [i[0] for i in idx]
        xs = sx[vi]; ys = sy[vi]; zs = depth[vi]
        if (zs <= 0.05).any() and view.startswith("persp"): continue
        x0, x1 = int(max(0, math.floor(xs.min()))), int(min(W - 1, math.ceil(xs.max())))
        y0, y1 = int(max(0, math.floor(ys.min()))), int(min(H - 1, math.ceil(ys.max())))
        if x0 > x1 or y0 > y1: continue
        den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
        if abs(den) < 1e-9: continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
        l0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
        l1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
        l2 = 1 - l0 - l1
        ins = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
        if not ins.any(): continue
        zz = l0 * zs[0] + l1 * zs[1] + l2 * zs[2]
        sub = zb[y0:y1 + 1, x0:x1 + 1]
        ok = ins & (zz < sub)
        im = tex(m)
        if im is not None and len(T):
            ti = [i[1] for i in idx]
            uu = l0 * T[ti[0], 0] + l1 * T[ti[1], 0] + l2 * T[ti[2], 0]
            vv = l0 * T[ti[0], 1] + l1 * T[ti[1], 1] + l2 * T[ti[2], 1]
            th, tw = im.shape[:2]
            px = (np.mod(uu, 1) * tw).astype(int).clip(0, tw - 1)
            py = ((1 - np.mod(vv, 1)) * th).astype(int).clip(0, th - 1)
            col = im[py, px]
            if os.environ.get("ALPHACUT"): ok &= col[..., 3] > 100
            col = col[..., :3]
        else:
            kd = mats.get(m, {}).get("kd", [.7, .7, .7])
            col = np.broadcast_to(np.array(kd, np.float32) * 255, gx.shape + (3,))
        nv = np.cross(V[vi[1]] - V[vi[0]], V[vi[2]] - V[vi[0]]); nn = np.linalg.norm(nv)
        sh = 0.55 + 0.45 * abs(float(nv @ light) / nn) if nn > 0 else 1
        sub[ok] = zz[ok]
        img[y0:y1 + 1, x0:x1 + 1][ok] = col[ok] * sh
    Image.fromarray(img.clip(0, 255).astype(np.uint8)).save(out)
    print("faces", len(faces))

if __name__ == "__main__":
    main()
