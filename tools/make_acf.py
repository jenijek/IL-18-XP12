#!/usr/bin/env python3
"""Generate il-18.acf (X-Plane 12) from the An-24RV-CE acf (template) + geometry measured on the Il-18 model.

Usage: make_acf.py template.acf geom.json stage1_objects_dir final_objects_dir out.acf
The template supplies the X-Plane 12 structure, systems defaults and the airfoil/control-surface layout
(GPLv3, An-24RV-CE by LincolnCFCruz); every dimension, mass, engine, tank, gear and object of the
Il-18 is written here. Coordinates: X-Plane acf frame = OBJ frame (x right, y up, z aft), feet.
Open the result once in Plane Maker 12 and save it: PM recomputes the derived wing drawing points.
"""
import sys, re, json, math, glob, os
import numpy as np

FT = 3.28084
LB = 2.20462

def fmt(v):
    if isinstance(v, str): return v
    if isinstance(v, (int, np.integer)): return str(int(v))
    return "%.9f" % float(v)

class ACF:
    def __init__(s, path):
        s.head, s.props, s.tail = [], {}, []
        s.order = []
        mode = "head"
        for line in open(path, encoding="latin1").read().split("\n"):
            if mode == "head":
                s.head.append(line)
                if line.strip() == "PROPERTIES_BEGIN": mode = "props"
            elif mode == "props":
                if line.startswith("P "):
                    k, _, v = line[2:].partition(" ")
                    if k not in s.props: s.order.append(k)
                    s.props[k] = v
                elif line.strip() == "PROPERTIES_END":
                    mode = "tail"; s.tail.append(line)
            else:
                s.tail.append(line)
    def __setitem__(s, k, v):
        if k not in s.props: s.order.append(k)
        s.props[k] = fmt(v)
    def __getitem__(s, k): return s.props[k]
    def keys(s, prefix): return [k for k in s.order if k.startswith(prefix)]
    def delete(s, prefix):
        for k in s.keys(prefix): del s.props[k]
        s.order = [k for k in s.order if not k.startswith(prefix)]
    def clone(s, src, dst):
        for k in s.keys(src): s[dst + k[len(src):]] = s.props[k]
    def write(s, path):
        with open(path, "w", encoding="latin1", newline="\n") as f:
            f.write("\n".join(s.head) + "\n")
            for k in s.order:
                if k in s.props: f.write("P %s %s\n" % (k, s.props[k]))
            f.write("\n".join(s.tail))

# ------------------------------------------------------------------ geometry helpers
def wing_seg(a, i, root_xyz_m, croot_m, ctip_m, semilen_m, sweep_deg, dihed_deg, left):
    p = "_wing/%d/" % i
    x, y, z = root_xyz_m
    a[p + "_part_x"] = (-abs(x) if left else abs(x)) * FT
    a[p + "_part_y"] = y * FT
    a[p + "_part_z"] = z * FT
    a[p + "_Croot"] = croot_m * FT; a[p + "_Ctip"] = ctip_m * FT
    a[p + "_semilen_SEG"] = semilen_m * FT
    a[p + "_sweep_design"] = sweep_deg
    a[p + "_dihed_design"] = dihed_deg

def qc_sweep(le_root_z, le_tip_z, croot, ctip, span):
    qr = le_root_z + 0.25 * croot; qt = le_tip_z + 0.25 * ctip
    return math.degrees(math.atan2(qt - qr, span))

def set_elems(a, i, key, first, last, val=1):
    for e in range(10):
        a["_wing/%d/%s/%d" % (i, key, e)] = val if first <= e <= last else 0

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
        for a0, n in tris: T.append(V[np.array(I[a0:a0+n]).reshape(-1, 3)])
    return np.concatenate(T)

def slice_pts(T, axis, val):
    d = T[:, :, axis] - val; pts = []
    for i, j in ((0, 1), (1, 2), (2, 0)):
        m = (d[:, i] * d[:, j]) < 0
        t = (d[m, i] / (d[m, i] - d[m, j]))[:, None]
        pts.append(T[m, i] + (T[m, j] - T[m, i]) * t)
    return np.concatenate(pts)

def body(a, i, part_xyz_m, stations, engn=-1):
    """stations: list of (z_m, yc_m, xc_m, radius_fn(angle_deg)->m). 18 points per station:
       r0..r8 right side top->bottom (22.5 deg), r9..r17 left side bottom->top (20 deg), as in the template."""
    p = "_body/%d/" % i
    px, py, pz = part_xyz_m
    a[p + "_part_x"] = px * FT; a[p + "_part_y"] = py * FT; a[p + "_part_z"] = pz * FT
    a[p + "_engn_for_body"] = engn; a[p + "_s_dim"] = len(stations); a[p + "_r_dim"] = 18
    a.delete(p + "_geo_xyz/")
    angs = [22.5 * r for r in range(9)] + [180 + 20 * (r - 8) for r in range(9, 18)]
    for s, (z, yc, xc, rf) in enumerate(stations):
        for r, ang in enumerate(angs):
            rr = rf(ang % 360)
            X = xc + rr * math.sin(math.radians(ang)); Y = yc + rr * math.cos(math.radians(ang))
            a[p + "_geo_xyz/%d,%d,0" % (s, r)] = (X - px) * FT
            a[p + "_geo_xyz/%d,%d,1" % (s, r)] = (Y - py) * FT
            a[p + "_geo_xyz/%d,%d,2" % (s, r)] = (z - pz) * FT
    rmax = max(rf(g) for (_, _, _, rf) in stations for g in range(0, 360, 30))
    a[p + "_part_rad"] = rmax * FT

def collapse_body(a, i):
    p = "_body/%d/" % i
    for k in a.keys(p + "_geo_xyz/"): a[k] = 0.0
    a[p + "_part_rad"] = 0.0

def collapse_wing(a, i, at_xyz_m):
    wing_seg(a, i, at_xyz_m, 0.03, 0.03, 0.03, 0, 0, at_xyz_m[0] < 0)

# ------------------------------------------------------------------ main
def main():
    tpl, geom_p, objdir, finaldir, out = sys.argv[1:6]
    a = ACF(tpl); G = json.load(open(geom_p))

    # ---- identity
    a["acf/_name"] = "Il-18D"
    a["acf/_descrip"] = "Ilyushin Il-18D (Four-engine turboprop)"
    a["acf/_ICAO"] = "IL18"
    a["acf/_manufacturer"] = "Ilyushin"
    if "acf/_ann_wav_file/11" in a.props:       # the only An-26 specific annunciator sound in the template
        a.props["acf/_ann_wav_file/11"] = ""
    # template's PANEL_2D/3D instrument lists (An-24 GPS/slip/map at An-24 panel positions) -> empty:
    # every Il-18 instrument is drawn by SASL3 on the 2048 panel (cockpit_3d/-PANELS-/Panel_Airliner.png)
    a.tail = ["PROPERTIES_END", "PANEL_2D_BEGIN", "PANEL_2D_END", "PANEL_3D_BEGIN", "PANEL_3D_END", ""]
    a["acf/_author"] = ("FS9 model, VC and textures: N. bazis, K. Konovalov, V. NAYINK, A. Kravchenko; FDE aav912; "
                        "XP12 port IL-18-XP12 (acf derived from An-24RV-CE, GPLv3)")

    # ---- masses / CG (FS9 Aircraft.cfg: empty 78202 lb, MTOW 141000 lb, empty CG 1.784 ft fwd, 0.16 ft up)
    a["acf/_m_empty"] = 78202.0
    a["acf/_m_max"] = 141000.0
    fuel_kg = {"c12": 3383, "cons": 803, "g1": 3864, "g0": 2599, "g2": 2870}
    total_kg = fuel_kg["c12"] + 2 * (fuel_kg["cons"] + fuel_kg["g1"] + fuel_kg["g0"] + fuel_kg["g2"])
    a["acf/_m_fuel_max_tot"] = total_kg * LB
    a["acf/_cgZ"] = -0.544 * FT; a["acf/_cgY"] = 0.049 * FT
    a["acf/_cgZ_fwd"] = -1.15 * FT; a["acf/_cgZ_aft"] = 0.06 * FT

    # ---- speeds (FS9 reference speeds; check against the RLE)
    a["acf/_Vso_kts"] = 84.0; a["acf/_Vs_kts"] = 100.0
    a["acf/_Vfe1_kts"] = 216.0; a["acf/_Vfem_kts"] = 162.0
    a["acf/_Vno_kts"] = 300.0; a["acf/_Vne_kts"] = 330.0; a["acf/_Mmo"] = 0.65
    a["acf/_Vmca_kts"] = 110.0

    # ---- flaps (FS9: 0/5/10/15/30 deg, 20 s full travel). Template's 0.1 s = An-24 SASL-driven flaps.
    for i, v in enumerate([0, 30, 5, 10, 15, 20, 25, 30, 30, 30]):
        a["acf/_flap1_dn/%d" % i] = float(v)
    a["acf/_flap_ext_time"] = 20.0

    # ---- eye points (FS eyepoint 42.056 fwd, -1.716 lat, 4.5 up ft)
    for k, x in (("acf/_pe_xyz", -0.523), ("acf/_pe_xyz_copilot", 0.523)):
        a[k + "/0"] = x * FT; a[k + "/1"] = 1.372 * FT; a[k + "/2"] = -12.819 * FT

    # ---- wing: three segments + ailerons on misc wings 17/18 (template layout)
    W = [w for w in G["wing"] if w["le"] > -2.5]          # drop slices through nacelles
    xs = np.array([w["span"] for w in W]); les = np.array([w["le"] for w in W])
    cs = np.array([w["te"] - w["le"] for w in W]); ys = np.array([w["y"] for w in W])
    ok = (xs > 2.5) & (xs < 18.0)
    kL = np.polyfit(xs[ok], les[ok], 1); kC = np.polyfit(xs[ok], cs[ok], 1); kY = np.polyfit(xs[ok], ys[ok], 1)
    LE = lambda x: float(np.polyval(kL, x)); C = lambda x: float(np.polyval(kC, x)); Yw = lambda x: float(np.polyval(kY, x))
    dihed = math.degrees(math.atan(kY[0]))
    cuts = [1.0, 4.5, 9.05, 18.7]
    AIL_IN, AIL_C = 12.0, 0.25
    for seg in range(3):
        x0, x1 = cuts[seg], cuts[seg + 1]
        sw = qc_sweep(LE(x0), LE(x1), C(x0), C(x1), x1 - x0)
        for side, i in ((True, 2 * seg), (False, 2 * seg + 1)):
            wing_seg(a, i, (x0, Yw(x0), LE(x0)), C(x0), C(x1), x1 - x0, sw, dihed, side)
            set_elems(a, i, "_flap1", 0, 9 if seg < 2 else 2)
    for i, side in ((6, True), (7, False)):
        collapse_wing(a, i, (18.7, Yw(18.7), LE(18.7)))
    # ailerons (all-moving misc wing behind the outer wing, like the template)
    x0, x1 = AIL_IN, 18.2
    for i, side in ((17, True), (18, False)):
        cr, ct = C(x0) * AIL_C, C(x1) * AIL_C
        wing_seg(a, i, (x0, Yw(x0), LE(x0) + C(x0) * (1 - AIL_C)), cr, ct, x1 - x0,
                 qc_sweep(LE(x0) + C(x0) * (1 - AIL_C), LE(x1) + C(x1) * (1 - AIL_C), cr, ct, x1 - x0), dihed, side)

    # ---- horizontal tail: stab 8/9 (60 % chord) + elevators 12/13 (40 %)
    H = [h for h in G["hstab"] if h["span"] > 1.5]
    hx = np.array([h["span"] for h in H]); hl = np.array([h["le"] for h in H]); hc = np.array([h["te"] - h["le"] for h in H])
    hy = float(np.median([h["y"] for h in H]))
    kHL = np.polyfit(hx, hl, 1); kHC = np.polyfit(hx, hc, 1)
    HL = lambda x: float(np.polyval(kHL, x)); HC = lambda x: float(np.polyval(kHC, x))
    x0, x1 = 0.95, 5.85
    for i, side in ((8, True), (9, False)):
        cr, ct = HC(x0) * 0.6, HC(x1) * 0.6
        wing_seg(a, i, (x0, hy, HL(x0)), cr, ct, x1 - x0, qc_sweep(HL(x0), HL(x1), cr, ct, x1 - x0), 0.5, side)
    for i, side in ((12, True), (13, False)):
        cr, ct = HC(x0) * 0.4, HC(x1) * 0.4
        l0, l1 = HL(x0) + HC(x0) * 0.6, HL(x1) + HC(x1) * 0.6
        wing_seg(a, i, (x0, hy, l0), cr, ct, x1 - x0, qc_sweep(l0, l1, cr, ct, x1 - x0), 0.5, side)

    # ---- fin 10 (62 %) + rudder 19 (38 %); vstab2 11 and misc 14-16 collapsed
    F = [f for f in G["fin"] if 2.9 < f["h"] < 7.5]
    fy = np.array([f["h"] for f in F]); fl = np.array([f["le"] for f in F]); fc = np.array([f["te"] - f["le"] for f in F])
    kFL = np.polyfit(fy, fl, 1); kFC = np.polyfit(fy, fc, 1)
    FL = lambda y: float(np.polyval(kFL, y)); FC = lambda y: float(np.polyval(kFC, y))
    y0, y1 = 2.6, 7.75
    cr, ct = FC(y0) * 0.62, FC(y1) * 0.62
    wing_seg(a, 10, (0.0, y0, FL(y0)), cr, ct, y1 - y0, qc_sweep(FL(y0), FL(y1), cr, ct, y1 - y0), 90.0, False)
    a["_wing/10/_part_x"] = 0.0
    cr, ct = FC(y0) * 0.38, FC(y1) * 0.38
    l0, l1 = FL(y0) + FC(y0) * 0.62, FL(y1) + FC(y1) * 0.62
    wing_seg(a, 19, (0.0, y0, l0), cr, ct, y1 - y0, qc_sweep(l0, l1, cr, ct, y1 - y0), 90.0, False)
    a["_wing/19/_part_x"] = 0.0
    for i in (11, 14):
        collapse_wing(a, i, (0.0, 2.6, FL(2.6)))
    for i in (15, 16):
        collapse_wing(a, i, ((1 if i == 15 else -1) * 1.0, hy, HL(1.0)))

    # ---- fuselage body 0 from the measured sections
    fus = G["fuselage"]
    angs = [k * 20.0 for k in range(18)]
    st = []
    for f in fus:
        r = f["r"]
        def rf(g, r=r):
            g %= 360; i0 = int(g // 20) % 18; i1 = (i0 + 1) % 18; t = (g - 20 * int(g // 20)) / 20
            return (r[i0] * (1 - t) + r[i1] * t)
        st.append((f["z"], f["yc"], 0.0, rf))
    body(a, 0, (0.0, 0.0, fus[0]["z"]), st)
    a["_body/0/_descrip"] = "FUSELAGE"

    # ---- engines: 4 x AI-20M, props AV-68I (4.5 m), hubs from the model
    hubs = [(-9.085, 0.515, -4.939), (-4.532, 0.265, -5.797), (4.477, 0.265, -5.797), (9.009, 0.515, -4.929)]
    for i in range(4):
        if i >= 2:
            a.delete("_engn/%d/" % i); a.clone("_engn/0/", "_engn/%d/" % i)
            a.delete("_prop/%d/" % i); a.clone("_prop/0/", "_prop/%d/" % i)
            a.delete("_blad/%d/" % i); a.clone("_blad/0/", "_blad/%d/" % i)
        x, y, z = hubs[i]
        p = "_engn/%d/" % i
        a[p + "_type"] = "TRB_FIX"
        a[p + "_part_x"] = x * FT; a[p + "_part_y"] = y * FT; a[p + "_part_z"] = z * FT
        a[p + "_power_max_limit"] = 4250.0
        a[p + "_thrust_max_limit"] = 2975.0
        a[p + "_RSC_redline_ENGN"] = 1.23E4; a[p + "_RSC_max_pwr_ENGN"] = 1.23E4
        q = "_prop/%d/" % i
        a[q + "_num_blades"] = 4.0; a[q + "_des_rpm_prp"] = 1075.0; a[q + "_prop_gear_rat"] = 12300.0 / 1075.0
        a[q + "_prop_dir"] = -1.0
        b = "_blad/%d/" % i
        a[b + "_part_x"] = x * FT; a[b + "_part_y"] = y * FT; a[b + "_part_z"] = z * FT
        a[b + "_semilen_SEG"] = 2.25 * FT
        a[b + "_Croot"] = 0.32 * FT; a[b + "_Ctip"] = 0.22 * FT
    a["acf/_num_engn"] = 4; a["acf/_num_prop"] = 4
    a["acf/_RSC_redline_ENGN"] = 1.23E4; a["acf/_RSC_maxgreen_ENGN"] = 1.23E4
    a["acf/_RSC_mingreen_ENGN"] = 1.2E4; a["acf/_RSC_mingov_FLT_ENGN"] = 1.2E4
    a["acf/_RSC_mingov_ENGN"] = 1.14E4; a["acf/_RSC_idlespeed_ENGN"] = 1.13E4

    # ---- nacelle bodies 21..24 measured around each hub (DVIGATELI geometry)
    T = load_tris([p for p in glob.glob(os.path.join(objdir, "ext_dvigateli*.obj"))])
    for i, (x0, y0, z0) in enumerate(hubs):
        near = T[(np.abs(T[:, :, 0].mean(1) - x0) < 1.2)]
        zend = float(near[:, :, 2].max()) - 0.05
        zs = np.linspace(z0 - 0.35, zend, 10)
        stn = []
        for k, zz in enumerate(zs):
            P = slice_pts(near, 2, zz)
            if len(P) < 6 or k == 0 or k == len(zs) - 1:
                stn.append((zz, y0, x0, lambda g: 0.0)); continue
            yc = (P[:, 1].max() + P[:, 1].min()) / 2
            dx = P[:, 0] - x0; dy = P[:, 1] - yc
            ang = np.degrees(np.arctan2(dx, dy)) % 360; rr = np.hypot(dx, dy)
            prof = [float(rr[np.abs((ang - g + 180) % 360 - 180) < 15].max()) if (np.abs((ang - g + 180) % 360 - 180) < 15).any() else float(rr.mean()) for g in range(0, 360, 20)]
            def rf(g, prof=prof):
                g %= 360; i0 = int(g // 20) % 18; i1 = (i0 + 1) % 18; t = (g - 20 * int(g // 20)) / 20
                return prof[i0] * (1 - t) + prof[i1] * t
            stn.append((zz, yc, x0, rf))
        bi = 21 + i
        if bi not in (21, 22): a.delete("_body/%d/" % bi); a.clone("_body/21/", "_body/%d/" % bi)
        body(a, bi, (x0, y0, z0), stn, engn=i)
        a["_body/%d/_descrip" % bi] = "NACELLE %d" % (i + 1)
    for i in (1, 2, 3): collapse_body(a, i)

    # ---- landing gear (FS9 contact points; wheel bottom y -2.789 m)
    G3 = [(0.0, -12.895, 0.350, -0.60, 0), (-4.499, 0.472, 0.450, -0.50, 1), (4.499, 0.472, 0.450, -0.50, 2)]
    for x, z, rad, top, i in G3:
        p = "_gear/%d/" % i
        a[p + "_gear_x"] = x * FT; a[p + "_gear_z"] = z * FT; a[p + "_gear_y"] = top * FT
        a[p + "_tire_radius"] = rad * FT
        a[p + "_leg_len"] = (top - (-2.789 + rad)) * FT
    a["_gear/0/_steerdeg_lospeed"] = 60.0; a["_gear/0/_steerdeg_hispeed"] = 10.0

    # ---- fuel tanks (FS9 groups), positions m -> ft
    tanks = [("No.12 centre", fuel_kg["c12"], (0.0, 0.0, 0.165)),
             ("L consumable No.1", fuel_kg["cons"], (-5.850, 0.899, -0.094)),
             ("R consumable No.3", fuel_kg["cons"], (5.850, 0.899, -0.094)),
             ("L group I", fuel_kg["g1"], (-7.500, 0.899, -0.200)),
             ("R group I", fuel_kg["g1"], (7.500, 0.899, -0.200)),
             ("L group 0 (No.8)", fuel_kg["g0"], (-15.301, 0.945, -0.043)),
             ("R group 0 (No.8)", fuel_kg["g0"], (15.301, 0.945, -0.043)),
             ("L group II", fuel_kg["g2"], (-3.167, 0.597, -0.098)),
             ("R group II", fuel_kg["g2"], (3.167, 0.597, -0.098))]
    for i, (nm, kg, (x, y, z)) in enumerate(tanks):
        a["acf/_tank_name/%d" % i] = nm
        a["acf/_tank_rat/%d" % i] = kg / total_kg
        a["acf/_tank_xyz/%d,0" % i] = x * FT; a["acf/_tank_xyz/%d,1" % i] = y * FT; a["acf/_tank_xyz/%d,2" % i] = z * FT

    # ---- attached objects
    a.delete("_obja/")
    objs = []
    names = sorted(os.path.basename(p) for p in glob.glob(os.path.join(finaldir, "*.obj")))
    objs.append(("../il-18_cockpit.obj", 4109))
    for n in names:
        if n.startswith("extglass"): objs.append((n, 8222))
        elif n.startswith("intglass"): objs.append((n, 8223))
        elif n == "ext_lights.obj": objs.append((n, 0))
        elif n.startswith("ext_"): objs.append((n, 24))
        elif n.startswith("int_"): objs.append((n, 141))
    objs.append(("../il-18_cockpit.obj", 2061))
    a["_obja/count"] = len(objs)
    for i, (n, fl) in enumerate(objs):
        p = "_obja/%d/" % i
        a[p + "_obj_flags"] = fl; a[p + "_v10_att_body"] = -1; a[p + "_v10_att_file_stl"] = n
        a[p + "_v10_att_gear"] = -1; a[p + "_v10_att_phi_ref"] = 0.0; a[p + "_v10_att_psi_ref"] = 0.0
        a[p + "_v10_att_the_ref"] = 0.0; a[p + "_v10_att_wing"] = -1
        a[p + "_v10_att_x_acf_prt_ref"] = 0.0; a[p + "_v10_att_y_acf_prt_ref"] = 0.0; a[p + "_v10_att_z_acf_prt_ref"] = 0.0
        a[p + "_v10_is_internal"] = 0; a[p + "_v10_steers_with_gear"] = 0

    a.write(out)
    rep = dict(wing_dihedral=round(dihed, 2), wing_le_slope=round(kL[0], 4), wing_chord_root=round(C(1.0), 2),
               wing_chord_tip=round(C(18.7), 2), span=round(2 * 18.7, 2),
               wing_area_m2=round(2 * sum((C(cuts[k]) + C(cuts[k + 1])) / 2 * (cuts[k + 1] - cuts[k]) for k in range(3)), 1),
               hstab_span=round(2 * 5.85, 2), fin_height=round(7.75 - 2.6, 2), objects=len(objs))
    print(json.dumps(rep, indent=1))

if __name__ == "__main__":
    main()
