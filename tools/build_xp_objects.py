#!/usr/bin/env python3
"""Build X-Plane 12 OBJ8 objects + textures from an FS9 MDL8 model.

Usage: build_xp_objects.py IL-18.mdl texture_dir panel.cfg out_dir

Writes into out_dir:
  objects/ext_*.obj, objects/int_*.obj, objects/vcx_*.obj   (static rest pose)
  objects/ext_props.obj      (3D blades/spinners, rotate with prop angle, hidden when disc)
  objects/*.png              (textures: opaque copies have alpha removed; *_a.png keep alpha)
  il-18_cockpit.obj          (VC gauge faces mapped into the 2048x2048 SASL3 panel texture)
  build_manifest.json        (what went where, gauge -> panel positions, animations to do)

Coordinates: FS model origin == X-Plane aircraft reference point; metres; x right, y up, z aft.
"""
import sys, os, json, math, re, shutil, importlib.util
from collections import defaultdict
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("mdl8", os.path.join(HERE, "mdl8_extract.py"))
mdl8 = importlib.util.module_from_spec(spec); spec.loader.exec_module(mdl8)
fsbmp = importlib.util.spec_from_file_location("fsbmp", os.path.join(HERE, "fsbmp2png.py"))
fsb = importlib.util.module_from_spec(fsbmp); fsbmp.loader.exec_module(fsb)

UNIT = mdl8.UNIT
PROP_VARS = {0xEE, 0xF2, 0xF6, 0xFA}
GEAR_VARS = {0xB4, 0xBC, 0x156}
# VC textures that only duplicate exterior parts seen through the windows
VC_EXTERIOR_DUP = {"VC_DVIGATELI.BMP", "IL-38_KRILO_T.BMP", "IL-22 KRILO.BMP", "PROP_18S.BMP",
                   "FYZZ_1.BMP", "FYZ22_1.BMP", "FYZ22_3.BMP", "IL-188_T.BMP"}
GAU_LAYOUT = {"$_GAU1": (0, 1), "$_GAU2": (1, 1), "$_GAU3": (0, 0)}   # (col,row-from-bottom) in 2048 panel

def slug(t):
    t = os.path.splitext(t)[0].lower()
    t = re.sub(r"[^a-z0-9]+", "_", t).strip("_")
    return t or "none"

def find_tex(texdir, name):
    want = name.lower()
    for f in os.listdir(texdir):
        if f.lower() == want: return os.path.join(texdir, f)
    return None

def lit_name(name):
    b, e = os.path.splitext(name)
    for cand in (re.sub(r"_t$", "_L", b, flags=re.I), b + "_L"):
        if cand.lower() != b.lower():
            yield cand + e

def cond_list(dr):
    out = []
    for c in dr["cond"]:
        op, off, data = c[0], c[1], bytes.fromhex(c[2])
        els = len(c) > 3
        if op == "0x24":
            var, lo, hi = int.from_bytes(data[0:2], "little"), int.from_bytes(data[2:4], "little"), int.from_bytes(data[4:6], "little")
            out.append(("ifin", var, lo, hi, els))
        elif op == "0xb3":
            var = int.from_bytes(data[2:4], "little")
            out.append(("iffloat", var, els))
    return out

class Obj8:
    def __init__(s, name, tex, lit=None, cockpit=False):
        s.name, s.tex, s.lit, s.cockpit = name, tex, lit, cockpit
        s.vt = []; s.vmap = {}; s.groups = []    # groups: (header_lines, idx list, footer_lines)
    def add_group(s, tris, header=(), footer=()):
        idx = []
        for tri in tris:
            for v in tri:
                k = tuple(round(x, 5) for x in v)
                if k not in s.vmap:
                    s.vmap[k] = len(s.vt); s.vt.append(k)
                idx.append(s.vmap[k])
        s.groups.append((list(header), idx, list(footer)))
    def tri_count(s): return sum(len(g[1]) for g in s.groups) // 3
    def write(s, path):
        allidx = []; cmds = []
        for header, idx, footer in s.groups:
            if not idx: continue
            cmds += header
            cmds.append("TRIS %d %d" % (len(allidx), len(idx)))
            cmds += footer
            allidx += idx
        with open(path, "w", newline="\n") as f:
            f.write("I\n800\nOBJ\n\n")
            f.write("TEXTURE %s\n" % s.tex)
            if s.lit: f.write("TEXTURE_LIT %s\n" % s.lit)
            f.write("\nPOINT_COUNTS %d 0 0 %d\n\n" % (len(s.vt), len(allidx)))
            for v in s.vt:
                f.write("VT %.5f %.5f %.5f %.4f %.4f %.4f %.5f %.5f\n" % v)
            f.write("\n")
            i = 0
            while i + 10 <= len(allidx):
                f.write("IDX10 " + " ".join(map(str, allidx[i:i+10])) + "\n"); i += 10
            while i < len(allidx):
                f.write("IDX %d\n" % allidx[i]); i += 1
            f.write("\n" + "\n".join(cmds) + "\n")

def tri_vertices(m, dr, uvmap=None):
    """Yield triangles as tuples of (x,y,z,nx,ny,nz,u,v) in X-Plane space, CW wrt normal."""
    out = []
    M4 = dr["M"]; vl = dr["vl"]; t = dr["idx"]
    cache = {}
    def V(li):
        if li not in cache:
            x, y, z, nx, ny, nz, u, v = m.vertex(vl, dr["base"] + li)
            X, Y, Z = mdl8.apply(M4, x, y, z); NX, NY, NZ = mdl8.applyn(M4, nx, ny, nz)
            U, VV = u, 1.0 - v
            if uvmap: U, VV = uvmap(U, VV)
            cache[li] = (X*UNIT, Y*UNIT, -Z*UNIT, NX, NY, -NZ, U, VV)
        return cache[li]
    for j in range(0, len(t) - 2, 3):
        a, b, c = V(t[j]), V(t[j+1]), V(t[j+2])
        e1 = [b[i]-a[i] for i in range(3)]; e2 = [c[i]-a[i] for i in range(3)]
        n = (e1[1]*e2[2]-e1[2]*e2[1], e1[2]*e2[0]-e1[0]*e2[2], e1[0]*e2[1]-e1[1]*e2[0])
        dn = sum(n[i]*(a[3+i]+b[3+i]+c[3+i]) for i in range(3))
        out.append((a, c, b) if dn > 0 else (a, b, c))     # X-Plane: clockwise wrt normal
    return out

def main():
    mdl_path, texdir, panelcfg, out = sys.argv[1:5]
    objdir = os.path.join(out, "objects"); os.makedirs(objdir, exist_ok=True)
    m = mdl8.M(mdl_path); m.run()
    vls = sorted(m.vlists)
    for dr in m.draws: dr["model"] = vls.index(dr["vl"])
    mats_all = {}
    for k, lst in m.matlists.items(): mats_all[k] = lst

    objs = {}; manifest = dict(objects={}, skipped=[], props=[], gear=[], textures={}, gauges=[], todo_anim=[])
    tex_needed = {}   # png name -> (source bmp, keep_alpha)

    def tex_of(dr):
        lst = m.texlists.get(dr["tl"], [])
        return lst[dr["tex"]] if dr["tex"] is not None and 0 <= dr["tex"] < len(lst) else "NONE"
    def translucent(dr):
        if dr["ml"] is None or dr["mat"] is None: return False
        a = mats_all[dr["ml"]][dr["mat"]][3]
        return 0.0 < a < 0.999
    def get_obj(key, texname, alpha, cockpit=False):
        if key in objs: return objs[key]
        if texname == "NONE":
            png = "fs_colors.png"; lit = None
        else:
            base = slug(texname) + ("_a" if alpha else "")
            png = base + ".png"
            src = find_tex(texdir, texname)
            if src: tex_needed[png] = (src, alpha)
            lit = None
            for ln in lit_name(texname):
                ls = find_tex(texdir, ln)
                if ls:
                    lit = slug(ln) + ".png"; tex_needed[lit] = (ls, False); break
        o = Obj8(key, png, lit, cockpit); objs[key] = o
        return o

    # --- palette texture for untextured (material colour) parts
    palette = {}
    def pal_uv(dr):
        mt = mats_all[dr["ml"]][dr["mat"]] if dr["ml"] is not None and dr["mat"] is not None else (0.7, 0.7, 0.7)
        col = tuple(int(max(0, min(1, c)) * 255) for c in mt[:3])
        if col not in palette: palette[col] = len(palette)
        i = palette[col]; cx, cy = i % 16, i // 16
        return lambda u, v: ((cx + .5) / 16, 1 - (cy + .5) / 16)

    for dr in m.draws:
        tex = tex_of(dr); conds = cond_list(dr); model = dr["model"]
        uvmap = pal_uv(dr) if tex == "NONE" else None
        prop_c = [c for c in conds if c[0] == "ifin" and c[1] in PROP_VARS]
        gear_c = [c for c in conds if c[0] == "iffloat" and c[1] in GEAR_VARS]
        vicalls = [a for a in dr["anim"] if a[0] == "vicall"]
        anims = [a for a in dr["anim"] if a[0] == "anim"]
        rec = dict(group=hex(dr["off"]), tex=tex, tris=len(dr["idx"]) // 3)
        if model == 0 and prop_c and vicalls:
            c = prop_c[-1]
            if c[4] or tex == "PROP_18S.BMP":       # 'else' variants and the FS blur disc: X-Plane draws its own disc
                manifest["skipped"].append(dict(rec, why="fs prop blur/else variant")); continue
            slow = (c[2] == 0 and c[3] == 0x1000)
            # pivot = translation of the VICALL in the draw's matrix chain = matrix origin
            vo, vz = vicalls[-1][2], vicalls[-1][3]          # hub origin and hub forward axis (FS z)
            piv = (vo[0]*UNIT, vo[1]*UNIT, -vo[2]*UNIT)
            ax = (vz[0], vz[1], -vz[2]); al = math.sqrt(sum(a*a for a in ax)) or 1
            dr["_axis"] = tuple(a/al for a in ax)
            dr["_piv"] = piv; dr["_slow"] = slow; dr["_var"] = c[1]
            manifest["props"].append(dict(rec, var=hex(c[1]), slow=slow, pivot=[round(p, 3) for p in piv], axis=[round(a, 4) for a in dr["_axis"]]))
            continue
        if model == 1 and tex.startswith("$_GAU"):
            col, row = GAU_LAYOUT[tex]
            o = get_obj("cockpit", "NONE", False, cockpit=True)
            uvm = lambda u, v, col=col, row=row: ((col + u) / 2.0, (row + v) / 2.0)
            o.add_group(tri_vertices(m, dr, uvm), header=["ATTR_cockpit"], footer=["ATTR_no_cockpit"])
            continue
        alpha = translucent(dr)
        if model == 0:
            pref = "ext_gears" if gear_c else "ext_" + slug(tex)
        else:
            pref = ("vcx_" if tex.upper() in VC_EXTERIOR_DUP else "int_") + slug(tex)
        key = pref + ("_glass" if alpha else "")
        o = get_obj(key, tex, alpha) if not pref.startswith("ext_gears") else get_obj(key + "_" + slug(tex), tex, alpha)
        hdr = []
        if gear_c: manifest["gear"].append(dict(rec, var=hex(gear_c[-1][1])))
        if anims: manifest["todo_anim"].append(dict(rec, obj=o.name, anim_keys=[a[2] for a in anims]))
        o.add_group(tri_vertices(m, dr, uvmap), header=hdr)

    # --- props: one object, per-engine rotation around the hub axis
    props = [dr for dr in m.draws if "_piv" in dr]
    if props:
        hubs = sorted({round(dr["_piv"][0], 1) for dr in props})
        po = Obj8("ext_props", slug("DVIGATELI.BMP") + ".png")
        src = find_tex(texdir, "DVIGATELI.BMP"); tex_needed[po.tex] = (src, False)
        for dr in props:
            eng = min(range(len(hubs)), key=lambda i: abs(hubs[i] - dr["_piv"][0]))
            px, py, pz = dr["_piv"]
            hdr = ["ANIM_begin",
                   ("ANIM_show 0 0 sim/flightmodel2/engines/prop_is_disc[%d]" if dr["_slow"]
                    else "ANIM_show 1 1 sim/flightmodel2/engines/prop_is_disc[%d]") % eng,
                   "ANIM_trans %.4f %.4f %.4f %.4f %.4f %.4f 0 0 no_ref" % (px, py, pz, px, py, pz),
                   "ANIM_rotate %.4f %.4f %.4f 0 360 0 360 sim/flightmodel2/engines/prop_rotation_angle_deg[%d]" % (dr["_axis"] + (eng,)),
                   "ANIM_trans %.4f %.4f %.4f %.4f %.4f %.4f 0 0 no_ref" % (-px, -py, -pz, -px, -py, -pz)]
            po.add_group(tri_vertices(m, dr), header=hdr, footer=["ANIM_end"])
        objs["ext_props"] = po
        manifest["prop_hubs_x"] = hubs

    # --- write objects
    for key, o in objs.items():
        if key == "cockpit":
            o.tex = "panel_blank.png"
            path = os.path.join(out, "il-18_cockpit.obj"); o.tex = "objects/panel_blank.png"
        else:
            path = os.path.join(objdir, key + ".obj")
        o.write(path)
        manifest["objects"][os.path.relpath(path, out)] = dict(tris=o.tri_count(), verts=len(o.vt), texture=o.tex, lit=o.lit)

    # --- textures
    for png, (src, keep_alpha) in tex_needed.items():
        if not src: continue
        im = fsb.convert(src)
        if not keep_alpha: im = im.convert("RGB")
        im.save(os.path.join(objdir, png))
        manifest["textures"][png] = dict(source=os.path.basename(src), alpha=keep_alpha)
    pim = Image.new("RGB", (64, 64), (180, 180, 180))
    for col, i in palette.items():
        cx, cy = i % 16, i // 16
        for yy in range(cy * 4, cy * 4 + 4):
            for xx in range(cx * 4, cx * 4 + 4): pim.putpixel((xx, yy), col)
    pim.save(os.path.join(objdir, "fs_colors.png"))
    Image.new("RGB", (4, 4), (0, 0, 0)).save(os.path.join(objdir, "panel_blank.png"))

    # --- gauges: FS VC gauge rectangles -> SASL3 2048 panel positions {x, y(from bottom), w, h}
    txt = open(panelcfg, "rb").read().decode("cp1251", "replace").replace("\r", "")
    sec = None; tex = None
    for line in txt.split("\n"):
        line = line.split("//")[0].strip()
        if line.startswith("["): sec = line.strip("[]").lower(); tex = None; continue
        if not sec or not sec.startswith("vcockpit"): continue
        if line.lower().startswith("texture="): tex = line.split("=", 1)[1].strip().upper()
        mm = re.match(r"gauge\d+\s*=\s*([^,]+),\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*(\d+))?\s*(?:,\s*(\d+))?", line, re.I)
        if mm and tex in GAU_LAYOUT:
            col, row = GAU_LAYOUT[tex]
            x, y = int(mm.group(2)), int(mm.group(3)); w = int(mm.group(4) or 0); h = int(mm.group(5) or w)
            manifest["gauges"].append(dict(section=sec, texture=tex, gauge=mm.group(1).strip(),
                                           fs_rect=[x, y, w, h],
                                           sasl_pos=[col*1024 + x, row*1024 + (1024 - y - h), w, h]))
    json.dump(manifest, open(os.path.join(out, "build_manifest.json"), "w"), indent=1, ensure_ascii=False)
    print("objects", len(objs), "props", len(props), "gauges", len(manifest["gauges"]),
          "textures", len(manifest["textures"]), "skipped", len(manifest["skipped"]))

if __name__ == "__main__":
    main()
