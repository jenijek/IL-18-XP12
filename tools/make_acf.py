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
    # side flag X-Plane uses for the control sign (left -1 / right +1). The template's misc-wing slots are
    # right-first (An-24: 12, 15, 17 right): placing a slot on the other side without this flag mirrored the
    # aileron (stick left -> roll right, 2026-11-23).
    a[p + "_is_right_mult"] = -1.0 if left else 1.0
    a[p + "_part_y"] = y * FT
    # root_xyz_m is the root LEADING EDGE; X-Plane places a wing by its root QUARTER CHORD (An-24 template:
    # PM geometry LE = _part_z - 0.25 * Croot). Until 2026-11-23 the LE went into _part_z: X-Plane put every
    # surface a quarter chord FORWARD of the model (wing 1.4 m, tail 0.5-0.8 m) -> CG ~25 % MAC aft of intended.
    a[p + "_part_z"] = (z + 0.25 * croot_m) * FT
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

# ------------------------------------------------------------------ RLE Il-18 (1972) data, chapter 1
RLE = dict(span_m=37.4, wing_area_m2=140.0, taper=3.0, dihedral_deg=3.0, aileron_area_m2=9.11, flap_area_m2=27.15,
           ht_area_m2=27.8, ht_span_m=11.8, elev_area_m2=9.56, stab_incidence_deg=-1.0, vt_area_m2=17.93,
           rudder_area_m2=6.65, gear_track_m=9.0, gear_base_m=12.75, mtow_kg=64000.0,
           cg_fwd_pct=16.0, cg_aft_pct=26.0, gear_ratio=11.452, empty_cg_pct=13.0,
           m_empty_equipped_kg=33760.0 + 907.5)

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

    # ---- masses (RLE 1.4, table 1-2): Il-18D empty 33 760 kg + standard service equipment 907.5 kg
    a["acf/_m_empty"] = RLE["m_empty_equipped_kg"] * LB
    a["acf/_m_max"] = RLE["mtow_kg"] * LB
    # fuel per RLE 6.6.1.3 / table 17 (0.785 kg/l): tank 12 4950 kg, group I 6440 kg/side (FS9 split of
    # tanks 1-8 kept in proportion), group II 2860 kg/side -> 23550 kg
    fs_g1 = {"cons": 803, "g1": 3864, "g0": 2599}; k1 = 6440.0 / sum(fs_g1.values())
    fuel_kg = {"c12": 4950, "cons": fs_g1["cons"] * k1, "g1": fs_g1["g1"] * k1, "g0": fs_g1["g0"] * k1, "g2": 2860}
    total_kg = fuel_kg["c12"] + 2 * (fuel_kg["cons"] + fuel_kg["g1"] + fuel_kg["g0"] + fuel_kg["g2"])
    a["acf/_m_fuel_max_tot"] = total_kg * LB

    # ---- speeds (RLE 1.3 limits, IAS; stall speeds from RLE fig. 1 at 64 t, engines idle)
    KT = 1 / 1.852
    a["acf/_Vso_kts"] = 208 * KT; a["acf/_Vs_kts"] = 248 * KT
    a["acf/_Vfe1_kts"] = 320 * KT; a["acf/_Vfem_kts"] = 300 * KT
    a["acf/_Vle_kts"] = 350 * KT
    a["acf/_Vno_kts"] = 510 * KT; a["acf/_Vne_kts"] = 610 * KT; a["acf/_Mmo"] = 0.65
    a["acf/_Vmca_kts"] = 110.0                         # not in RLE ch.1 -- TODO from ch.5 / flight test

    # ---- flaps (RLE 1.1.2: S 27.15 m2, span 23.87 m incl. the fuselage, take-off 15, landing 30 (max);
    #      TO book 4 ch.6: МПЗ-9А, full travel 14 s with both motors (28 s on one), retraction = extension).
    #      Slotted flap with a deflector vane (RLE: "щель между крылом, дефлектором и закрылком").
    #      FS9 model: x 1.15..11.9 per side, 0 -> 16 -> 31 deg (animated from flap1_deploy_ratio).
    a["acf/_flap_detents"] = 2
    for i, v in enumerate([0, 15, 30, 30, 30, 30, 30, 30, 30, 30, 30, 30]):
        a["acf/_flap1_dn/%d" % i] = float(v)
    a["acf/_flap_ext_time"] = 14.0; a["acf/_flap_ret_time"] = 14.0      # flap chord ratio: set with the wing
    # Lift increment: RLE stall speeds at 64 t (fig. 1, idle): 248 / 228 / 208 km/h at 0 / 15 / 30
    #   -> CLmax 1.54 / 1.83 / 2.19, airplane dCLmax(30) = 0.65; flapped area 93.2 of 140 m2 (0.666)
    #   -> section dCL at full flap ~ 0.65 / 0.666 = 0.98. Drag/moment: typical slotted flap with vane at 30 deg.
    #   Flight-test targets (docs/ACF_NOTES.md): stall 228 km/h at 15, 208 km/h at 30, 64 t, idle.
    a["acf/_flap1_cl"] = 0.98; a["acf/_flap1_cd"] = 0.12; a["acf/_flap1_cm"] = -0.24

    # ---- control surface travel (RLE 1.1.2-1.1.3)
    a["acf/_ailn1_up"] = 20.0; a["acf/_ailn1_dn"] = 20.0
    a["acf/_elev1_up"] = 24.5; a["acf/_elev1_dn"] = 15.0
    a["acf/_rudd1_lf"] = 25.0; a["acf/_rudd1_rt"] = 25.0

    # ---- eye points (FS eyepoint 42.056 fwd, -1.716 lat, 4.5 up ft)
    for k, x in (("acf/_pe_xyz", -0.523), ("acf/_pe_xyz_copilot", 0.523)):
        a[k + "/0"] = x * FT; a[k + "/1"] = 1.372 * FT; a[k + "/2"] = -12.819 * FT

    # ---- wing: RLE 1.1.2 planform (S 140 m2, b 37.4 m, taper 3.0 -> root chord 5.61 m on the centreline,
    #      tip 1.87 m, MAC 4.052 m), leading-edge line and height measured on the model.
    #      Four segments (wings 0-7): 0-4.5 centre section, 4.5-9.05, 9.05-12.0 (flaps end), 12.0-18.7
    #      (aileron span; main chord without the aileron, aileron = misc wings 17/18 behind it).
    W = [w for w in G["wing"] if w["le"] > -2.5]          # drop slices through nacelles
    xs = np.array([w["span"] for w in W]); les = np.array([w["le"] for w in W]); ys = np.array([w["y"] for w in W])
    ok = (xs > 2.5) & (xs < 18.0)
    kL = np.polyfit(xs[ok], les[ok], 1); kY = np.polyfit(xs[ok], ys[ok], 1)
    LE = lambda x: float(np.polyval(kL, x)); Yw = lambda x: float(np.polyval(kY, x))
    SEMI = RLE["span_m"] / 2
    CR = 2 * RLE["wing_area_m2"] / (RLE["span_m"] * (1 + 1 / RLE["taper"])); CT = CR / RLE["taper"]
    C = lambda x: CR + (CT - CR) * x / SEMI
    dihed = RLE["dihedral_deg"]
    def incid(x):                                     # RLE: +3 centre section and outer-wing root, +2 at the tips
        return 3.0 if x <= 4.5 else 3.0 - (x - 4.5) / (SEMI - 4.5)
    cuts = [0.02, 4.5, 9.05, 12.0, SEMI]           # root 2 cm off the centreline: part_x keeps its sign (L/R)
    AIL_IN = 12.0
    AIL_C = RLE["aileron_area_m2"] / 2 / ((C(AIL_IN) + C(SEMI)) / 2 * (SEMI - AIL_IN))
    def seg_incid(a, i, x0, x1):
        n = int(float(a["_wing/%d/_els" % i]))
        for e in range(10):
            a["_wing/%d/_incidence/%d" % (i, e)] = incid(x0 + (e + 0.5) * (x1 - x0) / n) if e < n else 0.0
    for i in (6, 7): a["_wing/%d/_els" % i] = 10      # template tip panel had 2 elements; now the 6.7 m aileron panel
    for seg in range(4):
        x0, x1 = cuts[seg], cuts[seg + 1]
        k = (1 - AIL_C) if seg == 3 else 1.0
        cr, ct = C(x0) * k, C(x1) * k
        sw = qc_sweep(LE(x0), LE(x1), cr, ct, x1 - x0)
        for side, i in ((True, 2 * seg), (False, 2 * seg + 1)):
            wing_seg(a, i, (x0, Yw(0.0) + (x0) * math.tan(math.radians(dihed)), LE(x0)), cr, ct, x1 - x0, sw, dihed, side)
            # flaps from the fuselage side (x 1.15, FS9 model / RLE span 23.87 m) to the aileron (x 12.0):
            # centre-section elements 0-1 (x < 0.92, inside the fuselage) carry no flap
            set_elems(a, i, "_flap1", 2 if seg == 0 else 0, 9 if seg < 3 else -1)
            seg_incid(a, i, x0, x1)
    for i, side in ((17, True), (18, False)):
        x0, x1 = AIL_IN, SEMI
        cr, ct = C(x0) * AIL_C, C(x1) * AIL_C
        l0, l1 = LE(x0) + C(x0) * (1 - AIL_C), LE(x1) + C(x1) * (1 - AIL_C)
        wing_seg(a, i, (x0, Yw(0.0) + x0 * math.tan(math.radians(dihed)), l0), cr, ct, x1 - x0,
                 qc_sweep(l0, l1, cr, ct, x1 - x0), dihed, side)
        seg_incid(a, i, x0, x1)
    # flap chord ratio from the RLE flap area over the flapped span (1.15..12 m per side)
    flapped = 2 * (C(1.15) + C(12.0)) / 2 * (12.0 - 1.15)
    RLE["flap_crat"] = RLE["flap_area_m2"] / flapped
    a["acf/_flap1_cratR"] = RLE["flap_crat"]; a["acf/_flap1_cratT"] = RLE["flap_crat"]
    # MAC and CG limits (RLE 1.5, % MAC; X-Plane takes one forward / one aft limit -> 16 % and 26 %)
    y_mac = SEMI / 3 * (1 + 2 / RLE["taper"]) / (1 + 1 / RLE["taper"])
    mac = 2 / 3 * CR * (1 + 1 / RLE["taper"] + 1 / RLE["taper"] ** 2) / (1 + 1 / RLE["taper"])
    le_mac = LE(y_mac)
    zpct = lambda pc: le_mac + pc / 100 * mac
    a["acf/_cgZ_fwd"] = zpct(RLE["cg_fwd_pct"]) * FT; a["acf/_cgZ_aft"] = zpct(RLE["cg_aft_pct"]) * FT
    # Empty-weight CG: not in the RLE (it refers to the RCZ loading manual). Derived from the RLE Il-18D layout
    # (table 3, 100 seats) with the payload stations in docs/WEIGHT_BALANCE.md (tools/wb_check.py): 13 % MAC
    # keeps every 100-pax phase inside the RLE limits (zero fuel 22 %, take-off 64 t 24.5 % <= 26 gear down,
    # cruise 23.8 % <= 24 gear up, landing 23.4 %); ferry with full fuel 17.3 % (RLE 18 gear down: +ballast per
    # RCZ). Until 2026-11-23: 11 % (ferry 16.1 %, below the gear-down forward limit).
    a["acf/_cgZ"] = zpct(RLE["empty_cg_pct"]) * FT; a["acf/_cgY"] = 0.049 * FT
    tank_z = lambda x: LE(x) + 0.30 * C(x)            # fuel between the spars (~12-50 % chord): centroid ~30 %

    # ---- horizontal tail: stab 8/9 (60 % chord) + elevators 12/13 (40 %)
    H = [h for h in G["hstab"] if h["span"] > 1.5]
    hx = np.array([h["span"] for h in H]); hl = np.array([h["le"] for h in H]); hc = np.array([h["te"] - h["le"] for h in H])
    hy = float(np.median([h["y"] for h in H]))
    kHL = np.polyfit(hx, hl, 1); kHC = np.polyfit(hx, hc, 1)
    HL = lambda x: float(np.polyval(kHL, x)); HC = lambda x: float(np.polyval(kHC, x))
    # RLE 1.1.3: HT 27.8 m2, span 11.8 m, elevator 9.56 m2 (with balance), stabilizer -1 deg.
    # Measured planform (LE line, taper) scaled to the RLE area; root on the centreline.
    x0, x1 = 0.02, RLE["ht_span_m"] / 2
    kh = RLE["ht_area_m2"] / (2 * (HC(x0) + HC(x1)) / 2 * (x1 - x0))
    EF = RLE["elev_area_m2"] / RLE["ht_area_m2"]
    for i, side in ((8, True), (9, False)):
        cr, ct = HC(x0) * kh * (1 - EF), HC(x1) * kh * (1 - EF)
        wing_seg(a, i, (x0, hy, HL(x0)), cr, ct, x1 - x0, qc_sweep(HL(x0), HL(x1), cr, ct, x1 - x0), 0.5, side)
    for i, side in ((12, True), (13, False)):
        cr, ct = HC(x0) * kh * EF, HC(x1) * kh * EF
        l0, l1 = HL(x0) + HC(x0) * kh * (1 - EF), HL(x1) + HC(x1) * kh * (1 - EF)
        wing_seg(a, i, (x0, hy, l0), cr, ct, x1 - x0, qc_sweep(l0, l1, cr, ct, x1 - x0), 0.5, side)
    for i in (8, 9, 12, 13):
        for e in range(10): a["_wing/%d/_incidence/%d" % (i, e)] = RLE["stab_incidence_deg"]

    # ---- fin 10 (62 %) + rudder 19 (38 %); vstab2 11 and misc 14-16 collapsed
    F = [f for f in G["fin"] if 2.9 < f["h"] < 7.5]
    fy = np.array([f["h"] for f in F]); fl = np.array([f["le"] for f in F]); fc = np.array([f["te"] - f["le"] for f in F])
    kFL = np.polyfit(fy, fl, 1); kFC = np.polyfit(fy, fc, 1)
    FL = lambda y: float(np.polyval(kFL, y)); FC = lambda y: float(np.polyval(kFC, y))
    # RLE 1.1.3: VT 17.93 m2, rudder 6.65 m2 -> measured fin planform scaled to the RLE area
    y0, y1 = 2.6, 7.75
    kf = RLE["vt_area_m2"] / ((FC(y0) + FC(y1)) / 2 * (y1 - y0))
    RF = RLE["rudder_area_m2"] / RLE["vt_area_m2"]
    cr, ct = FC(y0) * kf * (1 - RF), FC(y1) * kf * (1 - RF)
    wing_seg(a, 10, (0.0, y0, FL(y0)), cr, ct, y1 - y0, qc_sweep(FL(y0), FL(y1), cr, ct, y1 - y0), 90.0, False)
    a["_wing/10/_part_x"] = 0.0
    cr, ct = FC(y0) * kf * RF, FC(y1) * kf * RF
    l0, l1 = FL(y0) + FC(y0) * kf * (1 - RF), FL(y1) + FC(y1) * kf * (1 - RF)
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
        a["acf/_power_max_limit"] = 4250.0           # aircraft-level copy (was the An-24 AI-24's 2810 hp)
        a[p + "_thrust_max_limit"] = 2975.0
        a[p + "_RSC_redline_ENGN"] = 1.23E4; a[p + "_RSC_max_pwr_ENGN"] = 1.23E4
        q = "_prop/%d/" % i
        a[q + "_num_blades"] = 4.0; a[q + "_des_rpm_prp"] = 12300.0 / RLE["gear_ratio"]; a[q + "_prop_gear_rat"] = RLE["gear_ratio"]
        a[q + "_prop_dir"] = -1.0
        b = "_blad/%d/" % i
        a[b + "_part_x"] = x * FT; a[b + "_part_y"] = y * FT; a[b + "_part_z"] = z * FT
        a[b + "_semilen_SEG"] = 2.25 * FT
        a[b + "_Croot"] = 0.32 * FT; a[b + "_Ctip"] = 0.22 * FT
    a["acf/_num_engn"] = 4; a["acf/_num_prop"] = 4
    a["acf/_RSC_redline_ENGN"] = 1.23E4; a["acf/_RSC_maxgreen_ENGN"] = 1.23E4
    a["acf/_RSC_mingreen_ENGN"] = 1.2E4; a["acf/_RSC_mingov_FLT_ENGN"] = 1.2E4
    a["acf/_RSC_mingov_ENGN"] = 1.14E4; a["acf/_RSC_idlespeed_ENGN"] = 1.04E4      # RLE 1.6: ground idle 10400 rpm
    # SFC (lb/hp/h): RLE table 4 AI-20M take-off 1030 kg/h at 4250 ehp (H=0); cruise 0.197 kg/ehp/h at 8000 m
    # (Motor Sich). Part-power values keep the template ratio. Final tuning by the RLE cruise table 9 flights.
    sfc_lo = 1030.0 / 4250.0 * LB; sfc_hi = 0.197 * LB
    rlo = float(a["acf/_SFC_half_lo_PRP"]) / float(a["acf/_SFC_full_lo_PRP"])
    rhi = float(a["acf/_SFC_half_hi_PRP"]) / float(a["acf/_SFC_full_hi_PRP"])
    a["acf/_SFC_full_lo_PRP"] = sfc_lo; a["acf/_SFC_half_lo_PRP"] = sfc_lo * rlo
    a["acf/_SFC_full_hi_PRP"] = sfc_hi; a["acf/_SFC_half_hi_PRP"] = sfc_hi * rhi
    a["acf/_SFC_alt_hi_PRP"] = 8000 * FT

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
    TPL_GEAR = {i: {k: a["_gear/%d/%s" % (i, k)] for k in ("_strut_max_wgt_frc", "_strut_preload_frc", "_damp")}
                for i in range(3)}
    # RLE 1.1.1: track 9.0 m, parking base 12.75 m. FS9 contact points had a 13.37 m base with the mains at
    # z +0.472 (behind the rear axle of the bogie). Checked on the animated gear (2026-11-23, deploy 1): nose
    # tyre centre z -12.77, main bogies z -1.35..+0.49 (centre -0.43). Nose contact under the model's nose
    # wheel, mains at the RLE base (z -0.02, inside the bogie footprint): base 12.75 m.
    # Tyre bottoms: nose -2.732 m, main bogies -2.886 m. Contacts at the tyre bottoms: the OBJ lifts the gear by
    # tire_vertical_deflection_mtr, so the tyres stay on the ground under any strut compression.
    NOSE_Z = -12.77; MAIN_Z = NOSE_Z + 12.75
    G3 = [(0.0, NOSE_Z, 0.350, -0.60, 0, -2.732), (-4.499, MAIN_Z, 0.450, -0.50, 1, -2.886),
          (4.499, MAIN_Z, 0.450, -0.50, 2, -2.886)]
    for x, z, rad, top, i, bottom in G3:
        p = "_gear/%d/" % i
        a[p + "_gear_x"] = x * FT; a[p + "_gear_z"] = z * FT; a[p + "_gear_y"] = top * FT
        a[p + "_tire_radius"] = rad * FT
        a[p + "_leg_len"] = (top - (bottom + rad)) * FT
    a["_gear/0/_steerdeg_lospeed"] = 43.0;    # TO kn. 4 gl. I: wheels +-43 deg (handwheel +-270)
    a["_gear/0/_steerdeg_hispeed"] = 10.0
    for i in range(3): a["_gear/%d/_cyc_time" % i] = 16.0     # RLE 6.1: retraction 16-20 s, extension 12-14 s
    # Struts: the An-24 template carries 22.5 t. Static loads of the Il-18D at 64 t (base 12.75 m): mains up
    # to 47 % each (aft CG 26 % MAC) = 30.1 t = 66 300 lb, nose up to 9.1 % (forward CG 16 %) = 5.8 t = 12 900 lb.
    # Template shape kept: max-weight force = static load at MTOW, preload and damping scaled with it.
    # (With the template values the Il-18 sat on bottomed struts: gear "under the asphalt", props in the ground.)
    for i, load in ((0, 12900.0), (1, 66300.0), (2, 66300.0)):
        p = "_gear/%d/" % i
        k = load / float(TPL_GEAR[i]["_strut_max_wgt_frc"])
        a[p + "_strut_max_wgt_frc"] = load
        a[p + "_strut_preload_frc"] = float(TPL_GEAR[i]["_strut_preload_frc"]) * k
        a[p + "_damp"] = float(TPL_GEAR[i]["_damp"]) * k

    # ---- payload stations (Plane Maker 12 "Payloads"): RLE table 3, Il-18D summer layout 100 seats (20/65/15),
    #      seat zones measured on the FS9 cabin model; see docs/WEIGHT_BALANCE.md. role 0 = PAX, 1 = cargo.
    #      (The An-24 template's stations sat 7-19 m aft of our reference point.)
    ST = [("Crew cockpit (5)", -13.0, 400, 0), ("Cabin crew (4)", -5.0, 320, 0),
          ("Front cabin 20 seats", -9.8, 1600, 0), ("Main cabin fwd 22 seats", -1.2, 1760, 0),
          ("Main cabin mid 22 seats", 2.4, 1760, 0), ("Main cabin aft 21 seats", 6.0, 1680, 0),
          ("Rear cabin 15 seats", 9.7, 1200, 0), ("Fwd baggage hold", -7.5, 2000, 1), ("Aft baggage hold", 6.5, 2000, 1)]
    for i, (nm, z, kg, role) in enumerate(ST):
        a["acf/_fixed_name/%d" % i] = nm; a["acf/_fixed_max/%d" % i] = kg * LB; a["acf/_fixed_role/%d" % i] = role
        a["acf/_fixed_ref/%d,0" % i] = 0.0; a["acf/_fixed_ref/%d,1" % i] = 0.0; a["acf/_fixed_ref/%d,2" % i] = z * FT

    # ---- fuel tanks (FS9 groups), positions m -> ft
    # spanwise positions from FS9; chordwise from the wing (tank_z); height = the wing at that span
    # (FS9 had them 0.6-0.9 m above the wing, 2026-11-23)
    tank_y = lambda x: Yw(0.0) + abs(x) * math.tan(math.radians(dihed))
    tanks = [("No.12 centre", fuel_kg["c12"], (0.0, tank_y(0.0), tank_z(0.0))),
             ("L consumable No.1", fuel_kg["cons"], (-5.850, tank_y(5.85), tank_z(5.85))),
             ("R consumable No.3", fuel_kg["cons"], (5.850, tank_y(5.85), tank_z(5.85))),
             ("L group I", fuel_kg["g1"], (-7.500, tank_y(7.5), tank_z(7.5))),
             ("R group I", fuel_kg["g1"], (7.500, tank_y(7.5), tank_z(7.5))),
             ("L group 0 (No.8)", fuel_kg["g0"], (-15.301, tank_y(15.301), tank_z(15.301))),
             ("R group 0 (No.8)", fuel_kg["g0"], (15.301, tank_y(15.301), tank_z(15.301))),
             ("L group II", fuel_kg["g2"], (-3.167, tank_y(3.167), tank_z(3.167))),
             ("R group II", fuel_kg["g2"], (3.167, tank_y(3.167), tank_z(3.167)))]
    fuel_z = sum(kg * xyz[2] for _, kg, xyz in tanks) / total_kg
    m_e = RLE["m_empty_equipped_kg"]
    cg_full = (m_e * zpct(RLE["empty_cg_pct"]) + total_kg * fuel_z) / (m_e + total_kg)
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
        elif n in ("ext_lights.obj", "ext_props_an24.obj"): objs.append((n, 0))   # seen outside and from the cockpit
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
    cg_pct = lambda z: (z - le_mac) / mac * 100
    rep = dict(wing_dihedral=round(dihed, 2), wing_chord_root=round(CR, 3), wing_chord_tip=round(CT, 3),
               span=round(2 * SEMI, 2), wing_area_m2=round(2 * sum((C(cuts[k]) + C(cuts[k + 1])) / 2 * (cuts[k + 1] - cuts[k]) for k in range(4)), 2),
               mac_m=round(mac, 3), mac_y=round(y_mac, 3), mac_le_z=round(le_mac, 3),
               cg_fwd_z=round(zpct(RLE["cg_fwd_pct"]), 3), cg_aft_z=round(zpct(RLE["cg_aft_pct"]), 3),
               fs9_empty_cg_pct_mac=round(cg_pct(-0.544), 1), empty_cg_pct_mac=RLE["empty_cg_pct"],
               fuel_cg_pct_mac=round(cg_pct(fuel_z), 1), empty_plus_full_fuel_cg_pct=round(cg_pct(cg_full), 1), aileron_chord_ratio=round(AIL_C, 3),
               flap_chord_ratio=round(RLE["flap_crat"], 3), ht_scale=round(kh, 3), vt_scale=round(kf, 3),
               fuel_kg=round(total_kg), objects=len(objs))
    print(json.dumps(rep, indent=1))

if __name__ == "__main__":
    main()
