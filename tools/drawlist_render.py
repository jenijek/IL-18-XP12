#!/usr/bin/env python3
"""Rasterise a draw list from tools/sasl_render.lua into a PANEL_N x PANEL_N (default 4096) panel PNG (SASL origin bottom-left).

usage: drawlist_render.py drawlist.txt out.png [crop x,y,w,h in SASL coords] [scale]
"""
import sys, math
from PIL import Image

N = int(__import__("os").environ.get("PANEL_N", "4096"))


def main():
    dl, outp = sys.argv[1], sys.argv[2]
    P = Image.new("RGBA", (N, N), (45, 45, 45, 255))
    cache = {}
    clip = None

    def im(p):
        if p not in cache: cache[p] = Image.open(p).convert("RGBA")
        return cache[p]

    def paste(layer):
        if clip:
            x, y, w, h = clip
            m = Image.new("L", (N, N), 0)
            m.paste(255, (int(round(x)), int(round(N - y - h)), int(round(x + w)), int(round(N - y))))
            a = layer.getchannel("A"); from PIL import ImageChops
            layer.putalpha(ImageChops.multiply(a, m))
        P.alpha_composite(layer)

    for line in open(dl):
        s = line.split()
        if not s: continue
        if s[0] == "MISSING": print(line.strip()); continue
        if s[0] == "C": clip = tuple(map(float, s[1:5])); continue
        if s[0] == "C-": clip = None; continue
        if s[0] == "T":
            p = s[1]; x, y, w, h = map(float, s[2:6])
            if w < 0.5 or h < 0.5: continue
            src = im(p).resize((max(1, round(w)), max(1, round(h))), Image.LANCZOS)
            L = Image.new("RGBA", (N, N)); L.paste(src, (round(x), round(N - y - h))); paste(L)
        elif s[0] == "R":
            p = s[1]; a, rx, ry, x, y, w, h = map(float, s[2:9])
            src = im(p).resize((max(1, round(w)), max(1, round(h))), Image.LANCZOS)
            L = Image.new("RGBA", (N, N)); L.paste(src, (round(x), round(N - y - h)))
            # SASL: clockwise degrees about (rx, ry); PIL rotate is counter-clockwise about centre (image coords)
            L = L.rotate(-a, resample=Image.BICUBIC, center=(rx, N - ry))
            paste(L)
    if len(sys.argv) > 3:
        x, y, w, h = map(int, sys.argv[3].split(","))
        P = P.crop((x, N - y - h, x + w, N - y))
        if len(sys.argv) > 4:
            k = float(sys.argv[4]); P = P.resize((int(P.width * k), int(P.height * k)), Image.LANCZOS)
    P.save(outp)


if __name__ == "__main__":
    main()
