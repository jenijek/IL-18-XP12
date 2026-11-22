#!/usr/bin/env python3
"""Higher-quality software renderer for OBJ8 previews (bilinear textures, supersampling, glass pass).

Usage: render_hq.py out.png W H eye(x,y,z) target(x,y,z) fov SS texdir obj8 [obj8 ...]
Objects whose file name contains 'glass' or 'rainsector' are drawn translucent after the opaque pass.
"""
import sys, os, math
import numpy as np
from PIL import Image

def load_obj8(p):
    V = []; I = []; tris = []; tex = None
    for line in open(p):
        s = line.split()
        if not s: continue
        if s[0] == "TEXTURE": tex = s[1]
        elif s[0] == "VT": V.append([float(x) for x in s[1:9]])
        elif s[0] in ("IDX10", "IDX"): I += map(int, s[1:])
        elif s[0] == "TRIS": tris.append((int(s[1]), int(s[2])))
    idx = []
    for a, n in tris: idx += I[a:a+n]
    return np.array(V, np.float64).reshape(-1, 8), np.array(idx, np.int64).reshape(-1, 3), tex

def bilinear(im, u, v):
    th, tw = im.shape[:2]
    x = np.mod(u, 1) * tw - 0.5; y = (1 - np.mod(v, 1)) * th - 0.5
    x0 = np.floor(x).astype(int); y0 = np.floor(y).astype(int)
    fx = (x - x0)[..., None]; fy = (y - y0)[..., None]
    x0c = x0 % tw; x1c = (x0 + 1) % tw; y0c = y0.clip(0, th - 1); y1c = (y0 + 1).clip(0, th - 1)
    a = im[y0c, x0c]; b = im[y0c, x1c]; c = im[y1c, x0c]; d = im[y1c, x1c]
    return (a * (1 - fx) + b * fx) * (1 - fy) + (c * (1 - fx) + d * fx) * fy

def main():
    out, W, H, eye, tgt, fov, SS, texdir = sys.argv[1:9]
    files = sys.argv[9:]
    W, H, SS = int(W), int(H), int(SS); fov = float(fov)
    eye = np.array([float(x) for x in eye.split(",")]); tgt = np.array([float(x) for x in tgt.split(",")])
    RW, RH = W * SS, H * SS
    f = tgt - eye; f /= np.linalg.norm(f); up = np.array([0, 1, 0.0])
    r = np.cross(f, up); r /= np.linalg.norm(r); u = np.cross(r, f)
    foc = (RW / 2) / math.tan(math.radians(fov) / 2)
    # sky / ground background
    yy = np.linspace(1, -1, RH)[:, None, None]
    skyc = (1 - (yy + .1) / 1.1) * np.array([90, 70, 40]) + np.array([120, 165, 215])
    sky = np.where(yy > -0.1, skyc, np.array([95, 105, 80]))
    img = np.repeat(sky, RW, axis=1).astype(np.float32)
    zb = np.full((RH, RW), np.inf, np.float32)
    light = (-f + np.array([0, .6, 0])); light /= np.linalg.norm(light)
    texcache = {}
    def tex(path):
        if path not in texcache:
            fp = os.path.join(texdir, os.path.basename(path))
            texcache[path] = np.asarray(Image.open(fp).convert("RGBA"), np.float32) if os.path.exists(fp) else None
        return texcache[path]
    order = sorted(files, key=lambda p: ("glass" in p or "rainsector" in p))
    for p in order:
        V, F, tp = load_obj8(p)
        if not len(F): continue
        glass = "glass" in p or "rainsector" in p
        im = tex(tp)
        P = V[:, :3] - eye; x = P @ r; y = P @ u; z = P @ f
        sx = RW / 2 + foc * x / np.maximum(z, 1e-3); sy = RH / 2 - foc * y / np.maximum(z, 1e-3)
        clip = float(os.environ.get("CLIP_Y_MAX", "1e9"))
        for tri in F:
            if V[tri, 1].max() > clip: continue
            zs = z[tri]
            if (zs < 0.05).any(): continue
            xs = sx[tri]; ys = sy[tri]
            x0, x1 = int(max(0, math.floor(xs.min()))), int(min(RW - 1, math.ceil(xs.max())))
            y0, y1 = int(max(0, math.floor(ys.min()))), int(min(RH - 1, math.ceil(ys.max())))
            if x0 > x1 or y0 > y1: continue
            den = (ys[1] - ys[2]) * (xs[0] - xs[2]) + (xs[2] - xs[1]) * (ys[0] - ys[2])
            if abs(den) < 1e-9: continue
            gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + .5, np.arange(y0, y1 + 1) + .5)
            l0 = ((ys[1] - ys[2]) * (gx - xs[2]) + (xs[2] - xs[1]) * (gy - ys[2])) / den
            l1 = ((ys[2] - ys[0]) * (gx - xs[2]) + (xs[0] - xs[2]) * (gy - ys[2])) / den
            l2 = 1 - l0 - l1
            ins = (l0 >= -1e-4) & (l1 >= -1e-4) & (l2 >= -1e-4)
            if not ins.any(): continue
            # perspective-correct interpolation
            w0, w1, w2 = l0 / zs[0], l1 / zs[1], l2 / zs[2]; ws = w0 + w1 + w2
            zz = 1 / ws
            sub = zb[y0:y1 + 1, x0:x1 + 1]
            ok = ins & (zz < sub)
            if not ok.any(): continue
            tv = V[tri]
            uu = (w0 * tv[0, 6] + w1 * tv[1, 6] + w2 * tv[2, 6]) / ws
            vv = (w0 * tv[0, 7] + w1 * tv[1, 7] + w2 * tv[2, 7]) / ws
            if im is not None:
                col = bilinear(im, uu, vv)
            else:
                col = np.full(gx.shape + (4,), (25, 25, 25, 255), np.float32)
            n = (w0[..., None] * tv[0, 3:6] + w1[..., None] * tv[1, 3:6] + w2[..., None] * tv[2, 3:6])
            n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
            sh = (0.62 + 0.38 * np.abs(n @ light))[..., None]
            rgb = col[..., :3] * sh
            dst = img[y0:y1 + 1, x0:x1 + 1]
            if glass:
                a = (col[..., 3:4] / 255.0) * 0.35
                dst[ok] = dst[ok] * (1 - a[ok]) + rgb[ok] * a[ok]
            else:
                dst[ok] = rgb[ok]; sub[ok] = zz[ok]
    small = Image.fromarray(img.clip(0, 255).astype(np.uint8)).resize((W, H), Image.LANCZOS)
    small.save(out)

if __name__ == "__main__":
    main()
