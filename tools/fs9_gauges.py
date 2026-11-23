#!/usr/bin/env python3
"""FS9 C gauges (.gau, PE DLL) -> gauge catalogue + PNG layers for the SASL instruments.

For every gauge named in panel.cfg (docs/gauges_panel_map.csv) this tool:
  * finds the GAUGEHDR / element list in the DLL's .data section (FS9 SDK gauges.h HEADER layout):
      +0 element_type (0 static, 1 needle, 2 string, 3 slider, 4 icon, 5 moving image, 6 sprite)
      +4 resource_id   +8 position (x, y)   +16 previous position   +24 ofs (pivot/centre in the image)
      +32 gauge header +36 previous element +40 next element list  +48 image flags   +60 MODULE_VAR id
  * exports the referenced RT_BITMAP resources as PNG; FS9 draws pure black as transparent unless the
    element is the background, so black -> alpha 0 for every layer except the first static one.
Output (out = plugins/il-18/data/modules):
  <out>/images/fs9/<gau>/<id>.png     layer artwork
  <out>/core/fs9_gauge_data.lua       FS9G = { ["gau!Gauge"] = {size={w,h}, layers={...}} } (read by components/fs9_gauge.lua)
  docs/fs9_gauges.json                same catalogue for the offline preview tools
The needles' value->angle laws live in the gauges' C code (callbacks): they are set by hand in Lua, from the
dial artwork and the RLE ranges.

usage: fs9_gauges.py <FS9 Gauges dir> <gauges_panel_map.csv> <modules dir> <catalogue json>
"""
import csv, json, math, os, re, struct, sys
import xml.etree.ElementTree as ET
from PIL import Image
import numpy as np

TYPES = {0: "static", 1: "needle", 2: "string", 3: "slider", 4: "icon", 5: "moving", 6: "sprite"}


class PE:
    def __init__(s, path):
        d = s.d = open(path, "rb").read()
        pe = struct.unpack_from("<I", d, 0x3C)[0]
        nsec = struct.unpack_from("<H", d, pe + 6)[0]; optsz = struct.unpack_from("<H", d, pe + 20)[0]
        opt = pe + 24; s.base = struct.unpack_from("<I", d, opt + 28)[0]
        dd = opt + 96
        s.rsrc_rva = struct.unpack_from("<I", d, dd + 16)[0]
        s.secs = []
        for i in range(nsec):
            o = pe + 24 + optsz + 40 * i
            nm = d[o:o + 8].rstrip(b"\0").decode("latin1"); vs, va, rs, ra = struct.unpack_from("<IIII", d, o + 8)
            s.secs.append((nm, va, max(vs, rs), ra, rs))
    def off(s, rva):
        for nm, va, sz, ra, rs in s.secs:
            if va <= rva < va + sz: return rva - va + ra
    def va_off(s, v): return s.off(v - s.base)
    def sec(s, name): return [x for x in s.secs if x[0] == name][0]

    def bitmaps(s):
        d = s.d; base = s.off(s.rsrc_rva); out = {}
        def entries(o):
            nn, ni = struct.unpack_from("<HH", d, o + 12)
            for i in range(nn + ni):
                nid, ofs = struct.unpack_from("<II", d, o + 16 + 8 * i)
                if nid & 0x80000000: continue
                yield nid, ofs
        for t, o1 in entries(base):
            if t != 2: continue
            for name, o2 in entries(base + (o1 & 0x7FFFFFFF)):
                for lang, o3 in entries(base + (o2 & 0x7FFFFFFF)):
                    rva, sz = struct.unpack_from("<II", d, base + o3)
                    out[name] = d[s.off(rva):s.off(rva) + sz]
        return out

    def gauges(s):
        """{gauge name: [elements]} from GAUGEHDR structures: name pointer, then element list."""
        d = s.d; nm, va, sz, ra, rs = s.sec(".data")
        strs = {}
        for m in re.finditer(rb"([A-Za-z_][A-Za-z0-9_\-]{1,48})\0", d[ra:ra + rs]):
            strs[s.base + va + m.start()] = m.group(1).decode()
        # elements: words with a plausible type, a resource id and a gauge-header pointer at +32
        elems = {}
        for o in range(ra, ra + rs - 64, 4):
            typ, res = struct.unpack_from("<II", d, o)
            if typ > 6 or not 100 <= res < 70000: continue
            hdr = struct.unpack_from("<I", d, o + 32)[0]
            if not s.base <= hdr < s.base + 0x2000000: continue
            x, y, px, py, ox, oy = struct.unpack_from("<6i", d, o + 8)
            if not (-4000 < x < 4000 and -4000 < y < 4000 and -4000 < ox < 4000 and -4000 < oy < 4000): continue
            prev = struct.unpack_from("<I", d, o + 36)[0]
            var = struct.unpack_from("<I", d, o + 60)[0]
            elems.setdefault(hdr, []).append(dict(va=s.base + va + (o - ra), type=TYPES[typ], res=res, pos=[x, y],
                                                   ofs=[ox, oy], prev=prev, flags=struct.unpack_from("<I", d, o + 48)[0],
                                                   var=var))
        # gauge header -> name: the header holds a pointer to the name string within its first 64 bytes
        out = {}
        for hdr, els in elems.items():
            ho = s.va_off(hdr)
            if ho is None: continue
            name = None
            for k in range(0, 64, 4):
                p = struct.unpack_from("<I", d, ho + k)[0]
                if p in strs: name = strs[p]; break
            if not name: continue
            # draw order: FS renders from the background (no previous element) up through the chain
            by_va = {e["va"]: e for e in els}
            order = []
            roots = [e for e in els if e["prev"] not in by_va]
            seen = set()
            def walk(e):
                if e["va"] in seen: return
                seen.add(e["va"]); order.append(e)
                for c in els:
                    if c["prev"] == e["va"]: walk(c)
            for r in roots: walk(r)
            order.reverse()     # chain is stored front -> back; draw back -> front
            out.setdefault(name, order)
        return out


def bmp_png(data, keep_black):
    hs = struct.unpack_from("<I", data, 0)[0]; bpp = struct.unpack_from("<H", data, 14)[0]
    ncol = struct.unpack_from("<I", data, 32)[0] if hs >= 40 else 0
    if bpp <= 8 and ncol == 0: ncol = 1 << bpp
    import io
    hdr = b"BM" + struct.pack("<IHHI", 14 + len(data), 0, 0, 14 + hs + 4 * ncol)
    im = Image.open(io.BytesIO(hdr + data)).convert("RGBA")
    if not keep_black:
        a = np.array(im); black = (a[..., 0] < 6) & (a[..., 1] < 6) & (a[..., 2] < 6)
        a[black, 3] = 0; im = Image.fromarray(a)
    return im


def xml_gauge(folder, name, imgroot, gname):
    """FS9 XML gauge (folder + <name>.xml): static background, icons, rotating needles.
    Needle angle laws come from the <Nonlinearity> tables (Degrees = rotation from the bitmap direction,
    or X/Y points converted to a dial angle about the pivot)."""
    files = {f.lower(): f for f in os.listdir(folder)}
    fx = files.get(name.lower() + ".xml")
    if not fx: return None
    txt = open(os.path.join(folder, fx), "rb").read().decode("cp1251", "replace")
    try:
        root = ET.fromstring(txt)
    except ET.ParseError:
        return None
    layers = []
    def bmp(nm, keep_black):
        f = files.get(nm.lower())
        if not f: return None, None
        im = Image.open(os.path.join(folder, f)).convert("RGBA")
        if not keep_black:
            a = np.array(im); a[(a[..., 0] < 6) & (a[..., 1] < 6) & (a[..., 2] < 6), 3] = 0; im = Image.fromarray(a)
        rel = "fs9/%s/%s.png" % (gname, os.path.splitext(f)[0].lower())
        p = os.path.join(imgroot, gname, os.path.splitext(f)[0].lower() + ".png")
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if not os.path.exists(p): im.save(p, optimize=True)
        return rel, im.size
    def walk(el, ox, oy):
        for e in el:
            if e.tag != "Element": continue          # xxElement = disabled in the original
            pos = e.find("Position"); x = ox + int(float(pos.get("X", 0))) if pos is not None else ox
            y = oy + int(float(pos.get("Y", 0))) if pos is not None else oy
            img = e.find("Image"); rot = e.find("Rotate")
            if img is not None:
                rel, sz = bmp(img.get("Name"), False)
                if rel:
                    ax = img.find("Axis")
                    if rot is not None and ax is not None:
                        pt = ax.get("PointsTo", "North" if sz[1] > sz[0] else "East")
                        nl = []
                        nn = rot.find("Nonlinearity")
                        for it in (nn if nn is not None else []):
                            v = float(it.get("Value"))
                            if it.get("Degrees") is not None:
                                d = float(it.get("Degrees")) + (0 if pt == "North" else 90)
                            else:
                                d = math.degrees(math.atan2(float(it.get("X")) - x, -(float(it.get("Y")) - y)))
                            nl.append([v, round(d, 1)])
                        layers.append(dict(type="needle", res=len(layers), img=rel, size=list(sz), pos=[x, y],
                                           ofs=[int(float(ax.get("X"))), int(float(ax.get("Y")))], var=0,
                                           flags=0x4000 if img.get("Bright") or img.get("Luminous") else 0,
                                           pt=pt[0], nl=nl))
                    else:
                        layers.append(dict(type="icon", res=len(layers), img=rel, size=list(sz), pos=[x, y], ofs=[0, 0],
                                           var=0, flags=0))
            walk(e, x, y)
    top = root.find("Image")
    if top is not None:
        rel, sz = bmp(top.get("Name"), True)
        if rel: layers.append(dict(type="static", res=0, img=rel, size=list(sz), pos=[0, 0], ofs=[0, 0], var=0, flags=0))
    walk(root, 0, 0)
    return layers


def main():
    gdir, csvp, out, jout = sys.argv[1:5]
    rows = list(csv.DictReader(open(csvp, encoding="utf-8")))
    want = {}
    for r in rows:
        if "!" not in r["fs_gauge"]: continue
        g, n = r["fs_gauge"].split("!", 1); want.setdefault(g.lower(), set()).add(n)
    files = {os.path.splitext(f)[0].lower(): f for f in os.listdir(gdir) if f.lower().endswith(".gau")}
    cat = {}
    imgroot = os.path.join(out, "images", "fs9")
    os.makedirs(imgroot, exist_ok=True)
    dirs = {f.lower(): f for f in os.listdir(gdir) if os.path.isdir(os.path.join(gdir, f))}
    for g, names in sorted(want.items()):
        if g not in files and g in dirs:
            for n in sorted(names):
                layers = xml_gauge(os.path.join(gdir, dirs[g]), n, imgroot, g)
                if not layers: print("  %s!%s: no XML gauge" % (g, n)); continue
                bg = [l for l in layers if l["type"] == "static"]
                size = bg[0]["size"] if bg else [256, 256]
                cat["%s!%s" % (g, n)] = dict(size=size, layers=layers, xml=True)
            print(g, "(XML) gauges", len([c for c in cat if c.startswith(g + "!")]), "of", len(names))
            continue
        if g not in files: print("no .gau / folder for", g); continue
        pe = PE(os.path.join(gdir, files[g])); bms = pe.bitmaps(); gs = pe.gauges()
        gl = {k.lower(): k for k in gs}
        for n in sorted(names):
            k = gl.get(n.lower())
            if not k: print("  %s!%s: no element list found" % (g, n)); continue
            layers = []
            for i, e in enumerate(gs[k]):
                if e["res"] not in bms: continue
                im = bmp_png(bms[e["res"]], keep_black=(i == 0 and e["type"] == "static"))
                p = os.path.join(imgroot, g, "%d.png" % e["res"])
                os.makedirs(os.path.dirname(p), exist_ok=True)
                if not os.path.exists(p): im.save(p, optimize=True)
                # icon: the frames are the following resource ids (res, res+1, ...); exported with the same
                # black rule as frame 0 so that a static background of the same res can follow the frame too
                nfr = 1
                if e["type"] == "icon":
                    kb = any(l["res"] == e["res"] and l["type"] == "static" and j == 0 for j, l in enumerate(layers))
                    while e["res"] + nfr in bms:
                        pf = os.path.join(imgroot, g, "%d.png" % (e["res"] + nfr))
                        if not os.path.exists(pf): bmp_png(bms[e["res"] + nfr], keep_black=kb).save(pf, optimize=True)
                        nfr += 1
                layers.append(dict(type=e["type"], res=e["res"], img="fs9/%s/%d.png" % (g, e["res"]), size=list(im.size),
                                   pos=e["pos"], ofs=e["ofs"], var=e["var"], flags=e["flags"], frames=nfr))
            bg = [l for l in layers if l["pos"] == [0, 0] and l["type"] in ("static", "icon")]
            size = [max(l["size"][0] for l in bg), max(l["size"][1] for l in bg)] if bg else [256, 256]
            cat["%s!%s" % (g, n)] = dict(size=size, layers=layers)
        print(g, "gauges", len([c for c in cat if c.startswith(g + "!")]), "of", len(names))
    json.dump(cat, open(jout, "w"), indent=1)
    write_lua(cat, os.path.join(out, "core", "fs9_gauge_data.lua"))


def write_lua(cat, path):
    """Pure data table (no datarefs): safe to include from core at any time (Hard Rule 4)."""
    L = ["-- Generated by tools/fs9_gauges.py from the FS9 STT/IL18 gauge DLLs. Do not edit by hand.",
         "-- Per gauge: native size (FS pixels) and layers in draw order. Layer fields:",
         "--   t = static|icon|needle|moving|slider|sprite, img, w/h = image size, x/y = FS position (top-down),",
         "--   ox/oy = image point placed at x/y (needle pivot), lum = luminous (night-lit) layer, var = FS variable id,",
         "--   n = number of icon frames (images res, res+1, ... res+n-1; components/fs9_gauge.lua driver `frame`)",
         "--   XML gauges: res = layer index, pt = needle bitmap direction (E/N), nl = {value, dial deg} from <Nonlinearity>",
         "FS9G = {"]
    for k in sorted(cat):
        g = cat[k]
        L.append('  ["%s"] = { size = {%d, %d}, layers = {' % (k, g["size"][0], g["size"][1]))
        for l in g["layers"]:
            extra = ""
            if l.get("pt"): extra += ', pt = "%s"' % l["pt"]
            if l.get("frames", 1) > 1: extra += ", n = %d" % l["frames"]
            if l.get("nl"): extra += ", nl = {%s}" % ", ".join("{%g, %g}" % (a, b) for a, b in l["nl"])
            L.append('    { t = "%s", res = %d, img = "%s", w = %d, h = %d, x = %d, y = %d, ox = %d, oy = %d, lum = %s, var = %d%s },'
                     % (l["type"], l["res"], l["img"], l["size"][0], l["size"][1], l["pos"][0], l["pos"][1],
                        l["ofs"][0], l["ofs"][1], "true" if l["flags"] & 0x4000 else "false", l["var"], extra))
        L.append("  } },")
    L.append("}")
    open(path, "w", encoding="utf-8", newline="\n").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main()
