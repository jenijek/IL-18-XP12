#!/usr/bin/env python3
"""Merge X-Plane OBJ8 files into one Wavefront OBJ for previewing (ignores animation)."""
import sys, os
out = sys.argv[1]; files = sys.argv[2:]
vo = 1
with open(out, "w") as fo, open(os.path.splitext(out)[0] + ".mtl", "w") as fm:
    fo.write("mtllib %s\n" % os.path.basename(os.path.splitext(out)[0] + ".mtl"))
    for p in files:
        V = []; I = []; tex = None; tris = []
        for line in open(p):
            s = line.split()
            if not s: continue
            if s[0] == "TEXTURE": tex = s[1]
            elif s[0] == "VT": V.append(s[1:9])
            elif s[0] in ("IDX10", "IDX"): I += map(int, s[1:])
            elif s[0] == "TRIS": tris.append((int(s[1]), int(s[2])))
        name = os.path.splitext(os.path.basename(p))[0]
        fm.write("newmtl %s\nmap_Kd %s\n" % (name, os.path.basename(tex)))
        for v in V:
            fo.write("v %s %s %s\nvn %s %s %s\nvt %s %s\n" % tuple(v))
        fo.write("g %s\nusemtl %s\n" % (name, name))
        for a, n in tris:
            for k in range(a, a + n, 3):
                i, j, l = I[k] + vo, I[k+1] + vo, I[k+2] + vo
                fo.write("f %d/%d/%d %d/%d/%d %d/%d/%d\n" % (i, i, i, j, j, j, l, l, l))
        vo += len(V)
