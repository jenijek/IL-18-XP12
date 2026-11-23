#!/usr/bin/env python3
"""FS2002/FS9 MDL8 (MakeMDL) -> geometry extractor.

Interprets the BGL chunk of an MDL8 file and records every DRAW_TRI_LIST
together with its world transform, material, texture, mouse-rect and the
stack of conditions/animations that guard it.

Usage: mdl8_extract.py IL-18.mdl out_dir
Output: out_dir/<model>.json  (draw records + texture/material tables)
        out_dir/<model>.obj/.mtl (Wavefront, metres, X-Plane axes: x right, y up, z aft)
"""
import struct, sys, os, json, math

UNIT = 1.0 / 1024.0          # MDL8 SUPER_SCALE 6 -> 1/1024 m per unit

def mat_mul(a, b):  # 4x4 row-major, row-vector convention: v' = v*a*b
    return [[sum(a[i][k]*b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]
I4 = [[1,0,0,0],[0,1,0,0],[0,0,1,0],[0,0,0,1]]
def tr(x, y, z): return [[1,0,0,0],[0,1,0,0],[0,0,1,0],[x,y,z,1]]

# Optional animation evaluation: {dict key: frame}. None = static export (translation offsets only, as before).
ANIM_FRAMES = None
QUAT_TRANSPOSE = True          # verified on the Il-18 main gear: retracted pose lies inside the nacelle

def quat_rows(x, y, z, w):
    """Rotation of a unit quaternion as a 4x4 for the row-vector convention used here."""
    n = math.sqrt(x*x + y*y + z*z + w*w) or 1.0; x, y, z, w = x/n, y/n, z/n, w/n
    R = [[1-2*(y*y+z*z), 2*(x*y+z*w),   2*(x*z-y*w),   0],
         [2*(x*y-z*w),   1-2*(x*x+z*z), 2*(y*z+x*w),   0],
         [2*(x*z+y*w),   2*(y*z-x*w),   1-2*(x*x+y*y), 0],
         [0, 0, 0, 1]]
    if QUAT_TRANSPOSE: R = [[R[j][i] for j in range(4)] for i in range(4)]
    return R

FIXED = {0x00:2,0x02:2,0x0D:4,0x22:2,0x23:4,0x39:8,0x3A:12,0x34:10,0x40:4,0x41:6,
         0x88:6,0x8A:6,0x96:6,0xBC:6,0x89:6,0xAD:30,0xAC:4,0xC0:4,0x46:22,0xBD:2,
         0xB2:44,0x9E:20,0xC2:26,0xC1:16,0x26:6,0xAE:2,0xB8:6,0x24:10,0xAF:50,
         0xB3:16,0x3B:6,0x8E:4}

class M:
    def __init__(s, path):
        s.d = open(path, "rb").read()
        d = s.d
        assert d[8:12] == b"MDL8", "not an MDL8 file"
        o = 12; s.chunks = {}
        while o < len(d) - 8:
            cid = d[o:o+4]; sz = struct.unpack_from("<I", d, o+4)[0]
            s.chunks[cid] = (o+8, sz); o += 8 + sz + (sz & 1)
        s.b0, sz = s.chunks[b"BGL "]; s.b1 = s.b0 + sz
        s.dict_off = s.chunks[b"DICT"]

    def u16(s, o): return struct.unpack_from("<H", s.d, o)[0]
    def s16(s, o): return struct.unpack_from("<h", s.d, o)[0]
    def s32(s, o): return struct.unpack_from("<i", s.d, o)[0]

    def length(s, o):
        op = s.u16(o)
        if op == 0xB7: return 8 + 80*s.u16(o+2)
        if op == 0xB6: return 8 + 68*s.u16(o+2)
        if op == 0xB5: return 8 + 32*s.u16(o+2)
        if op == 0xBF: return 4 + 44*s.u16(o+2)
        if op == 0xB9: return 8 + 2*s.u16(o+6)
        return FIXED[op]

    def run(s):
        d = s.d
        s.texlists = {}; s.matlists = {}; s.vlists = {}
        s.draws = []; s.lights = []
        visited_draw = set(); branch_seen = set(); light_seen = set()
        # state
        st = dict(tex=None, mat=None, vl=None, mr=-1, model=-1, cond=(), anim=())
        def exec_(o, M4, st, depth=0):
            if depth > 200: return
            while s.b0 <= o < s.b1:
                op = s.u16(o); n = s.length(o)
                if op == 0xB7:
                    cnt = s.u16(o+2); lst = []
                    for i in range(cnt):
                        e = o + 8 + 80*i
                        name = d[e+16:e+80].split(b"\0")[0].decode("latin1")
                        lst.append(name)
                    s.texlists[o] = lst; st["tl"] = o
                elif op == 0xB6:
                    cnt = s.u16(o+2)
                    s.matlists[o] = [struct.unpack_from("<17f", d, o+8+68*i) for i in range(cnt)]
                    st["ml"] = o
                elif op == 0xB5:
                    st["vl"] = o
                    if o not in s.vlists: s.vlists[o] = s.u16(o+2)
                elif op == 0xBC:
                    st["model"] += 1
                elif op == 0xB8:
                    st["mat"] = s.u16(o+2); st["tex"] = s.s16(o+4)
                elif op == 0xC0:
                    st["mr"] = s.s16(o+2)
                elif op == 0xBF:
                    st["mrl"] = o
                elif op == 0xB9:
                    key = (o, tuple(round(v, 2) for r in M4 for v in r))
                    if key not in visited_draw:
                        visited_draw.add(key)
                        base, vc, ic = s.u16(o+2), s.u16(o+4), s.u16(o+6)
                        idx = struct.unpack_from("<%dH" % ic, d, o+8)
                        s.draws.append(dict(off=o, model=st["model"], vl=st["vl"], tl=st.get("tl"),
                            ml=st.get("ml"), mat=st["mat"], tex=st["tex"], mr=st["mr"],
                            base=base, vc=vc, idx=idx, M=M4, cond=st["cond"], anim=st["anim"], mrl=st.get("mrl")))
                elif op == 0xB2 and (o, tuple(round(v, 2) for r in M4 for v in r)) not in light_seen:
                    light_seen.add((o, tuple(round(v, 2) for r in M4 for v in r)))
                    x, y, z = struct.unpack_from("<3f", d, o+4)
                    s.lights.append(dict(off=o, type=s.u16(o+2), pos=(x, y, z), M=M4,
                                         color="%08x" % struct.unpack_from("<I", d, o+28)[0],
                                         cond=st["cond"]))
                elif op == 0xAF:
                    t = struct.unpack_from("<3f", d, o+2); r = struct.unpack_from("<9f", d, o+14)
                    L = [[r[0],r[1],r[2],0],[r[3],r[4],r[5],0],[r[6],r[7],r[8],0],[t[0],t[1],t[2],1]]
                    nst = dict(st); nst["anim"] = st["anim"] + (("mat", o),)
                    e = exec_(o+n, mat_mul(L, M4), nst, depth+1)
                    if e is None: return None
                    o = e; continue
                elif op == 0xAD:
                    t = struct.unpack_from("<3f", d, o+18)
                    key = struct.unpack_from("<i", d, o+6)[0]
                    nst = dict(st); nst["anim"] = st["anim"] + (("anim", o, key),)
                    L = tr(*t)
                    if ANIM_FRAMES is not None and key in ANIM_FRAMES:
                        tab = s.anim_table(o)
                        if tab: L = mat_mul(s.anim_eval(tab, ANIM_FRAMES[key]), L)
                    e = exec_(o+n, mat_mul(L, M4), nst, depth+1)
                    if e is None: return None
                    o = e; continue
                elif op == 0xAE:
                    return o + n       # pop transform: resume caller after END
                elif op == 0x46:
                    x, y, z = s.s16(o+4), s.s16(o+6), s.s16(o+8)
                    NM = mat_mul(tr(x, y, z), M4)
                    nst = dict(st); nst["anim"] = st["anim"] + (("vicall", o, tuple(NM[3][:3]), tuple(NM[2][:3])),)
                    exec_(o + s.s16(o+2), NM, nst, depth+1)
                elif op in (0x23, 0x3B, 0x40, 0x41):
                    exec_(o + s.s16(o+2), M4, dict(st), depth+1)
                elif op == 0x8A:
                    exec_(o + s.s32(o+2), M4, dict(st), depth+1)
                elif op == 0x0D:
                    o = o + s.s16(o+2); continue
                elif op == 0x88:
                    o = o + s.s32(o+2); continue
                elif op == 0x96:      # crash block: skip
                    o = o + s.s16(o+2); continue
                elif op in (0x39, 0x24, 0x3A, 0xB3, 0x34):
                    tag = (hex(op), o, d[o+4:o+n].hex())
                    tgt = o + s.s16(o+2)
                    bkey = (tgt, tuple(round(v, 2) for r in M4 for v in r), st["model"])
                    if bkey not in branch_seen:
                        branch_seen.add(bkey)
                        bst = dict(st); bst["cond"] = st["cond"] + (tag + ("else",),)
                        r = exec_(tgt, M4, bst, depth+1)
                    st = dict(st); st["cond"] = st["cond"] + (tag,)
                elif op in (0x22, 0x00, 0xBD):
                    return None if op != 0x22 else None
                o += n
            return None
        exec_(s.b0, I4, st)

    def anim_table(s, o):
        """Keyframe table of a BGL_ANIMATE_INDIRECT: found through the LOCAL_BASE_32 (0x89) just before it.
        Layout: dw type, real4 prev, real4[16] cached matrix, dw count, then count x (frame, 4 values)."""
        # The table address is LOCAL_BASE + the record's own offset (dw at +14). Several ANIMATE_INDIRECT
        # records can follow one LOCAL_BASE back to back (translation then rotation, e.g. the flaps):
        # walk back over them to the 0x89.
        b = o
        while s.u16(b - 6) != 0x89:
            if s.u16(b - 30) != 0xAD: return None
            b -= 30
        t = b - 6 + s.s32(b - 4) + s.s32(o + 14)
        typ = s.u16(t); cnt = s.u16(t + 70)
        if typ not in (1, 3) or not 0 < cnt < 4000: return None
        sz = 20 if typ == 3 else 16
        return typ, [struct.unpack_from("<%df" % (sz // 4), s.d, t + 72 + i * sz) for i in range(cnt)]
    def anim_eval(s, tab, f):
        typ, ks = tab
        if f <= ks[0][0]: a = b = ks[0]; u = 0.0
        elif f >= ks[-1][0]: a = b = ks[-1]; u = 0.0
        else:
            j = next(i for i in range(1, len(ks)) if ks[i][0] >= f); a, b = ks[j-1], ks[j]
            u = (f - a[0]) / ((b[0] - a[0]) or 1.0)
        v = [a[i] + (b[i] - a[i]) * u for i in range(1, len(a))]
        if typ == 1: return tr(*v)
        return quat_rows(*v)

    def vertex(s, vl, i):
        return struct.unpack_from("<8f", s.d, vl + 8 + 32*i)

def apply(M4, x, y, z):
    return (x*M4[0][0]+y*M4[1][0]+z*M4[2][0]+M4[3][0],
            x*M4[0][1]+y*M4[1][1]+z*M4[2][1]+M4[3][1],
            x*M4[0][2]+y*M4[1][2]+z*M4[2][2]+M4[3][2])
def applyn(M4, x, y, z):
    v = (x*M4[0][0]+y*M4[1][0]+z*M4[2][0], x*M4[0][1]+y*M4[1][1]+z*M4[2][1], x*M4[0][2]+y*M4[1][2]+z*M4[2][2])
    l = math.sqrt(sum(c*c for c in v)) or 1.0
    return tuple(c/l for c in v)

def main():
    src, out = sys.argv[1], sys.argv[2]
    os.makedirs(out, exist_ok=True)
    m = M(src); m.run()
    vls = sorted(m.vlists)
    for dr in m.draws: dr["model"] = vls.index(dr["vl"])
    print("draws", len(m.draws), "lights", len(m.lights), "vertex lists", m.vlists)
    names = {0: "exterior", 1: "vc"}
    meta = dict(texlists=m.texlists and {hex(k): v for k, v in m.texlists.items()},
                draws=[], lights=[])
    for mi in sorted(set(dr["model"] for dr in m.draws)):
        nm = names.get(mi, "model%d" % mi)
        objp = os.path.join(out, nm + ".obj"); mtlp = os.path.join(out, nm + ".mtl")
        vi = 1; mats = {}
        with open(objp, "w") as fo:
            fo.write("# extracted from %s, model %d, metres, FS axes converted: x right, y up, z aft\nmtllib %s\n"
                     % (os.path.basename(src), mi, os.path.basename(mtlp)))
            for k, dr in enumerate(x for x in m.draws if x["model"] == mi):
                tex = m.texlists[dr["tl"]][dr["tex"]] if dr["tex"] is not None and 0 <= dr["tex"] < len(m.texlists[dr["tl"]]) else "NONE"
                mname = "m%s_%s" % (dr["mat"], tex.replace(" ", "_"))
                mats[mname] = (tex, m.matlists[dr["ml"]][dr["mat"]] if dr["ml"] and dr["mat"] is not None else None)
                used = sorted(set(dr["idx"]))
                remap = {}
                for li in used:
                    x, y, z, nx, ny, nz, u, v = m.vertex(dr["vl"], dr["base"] + li)
                    X, Y, Z = apply(dr["M"], x, y, z); NX, NY, NZ = applyn(dr["M"], nx, ny, nz)
                    # FS (x right, y up, z fwd) units 1/1024 -> X-Plane (x right, y up, z aft) metres
                    fo.write("v %.5f %.5f %.5f\nvn %.4f %.4f %.4f\nvt %.5f %.5f\n" %
                             (X*UNIT, Y*UNIT, -Z*UNIT, NX, NY, -NZ, u, 1.0 - v))
                    remap[li] = vi; vi += 1
                fo.write("g d%05d_%x\nusemtl %s\n" % (k, dr["off"], mname))
                t = dr["idx"]
                for j in range(0, len(t) - 2, 3):
                    a, b, c = remap[t[j]], remap[t[j+1]], remap[t[j+2]]
                    # z mirror flips handedness -> reverse winding
                    fo.write("f %d/%d/%d %d/%d/%d %d/%d/%d\n" % (a, a, a, c, c, c, b, b, b))
                meta["draws"].append(dict(model=nm, group="d%05d_%x" % (k, dr["off"]), tex=tex,
                    mat=dr["mat"], mouserect=dr["mr"], tris=len(t)//3,
                    cond=[list(c) for c in dr["cond"]], anim=[list(a[:3]) for a in dr["anim"]]))
        with open(mtlp, "w") as fm:
            for mname, (tex, mt) in mats.items():
                fm.write("newmtl %s\n" % mname)
                if mt: fm.write("Kd %.3f %.3f %.3f\nd %.3f\n" % (mt[0], mt[1], mt[2], mt[3]))
                if tex != "NONE": fm.write("map_Kd textures/%s\n" % tex)
        print(nm, "vertices written", vi - 1)
    for L in m.lights:
        p = apply(L["M"], *L["pos"])
        meta["lights"].append(dict(type=L["type"], pos=[p[0]*UNIT, p[1]*UNIT, -p[2]*UNIT], color=L["color"],
                                   cond=[list(c) for c in L["cond"]]))
    json.dump(meta, open(os.path.join(out, "extract.json"), "w"), indent=1, ensure_ascii=False)

if __name__ == "__main__":
    main()
