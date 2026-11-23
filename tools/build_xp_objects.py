#!/usr/bin/env python3
"""Build X-Plane 12 OBJ8 objects + textures from an FS9 MDL8 model.

Usage: build_xp_objects.py IL-18.mdl texture_dir panel.cfg out_dir

Writes into out_dir:
  objects/ext_*.obj, objects/int_*.obj, objects/vcx_*.obj   (static rest pose)
  objects/ext_props.obj      (3D blades/spinners, rotate with prop angle, hidden when disc)
  objects/*.png              (textures: opaque copies have alpha removed; *_a.png keep alpha)
  il-18_cockpit.obj          (VC gauge faces mapped into the SASL3 panel texture, normalised UVs of the 2048 layout)
  build_manifest.json        (what went where, gauge -> panel positions, animations to do)

Coordinates: FS model origin == X-Plane aircraft reference point; metres; x right, y up, z aft.
"""
import sys, os, json, math, re, struct, shutil, importlib.util
from collections import defaultdict
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("mdl8", os.path.join(HERE, "mdl8_extract.py"))
mdl8 = importlib.util.module_from_spec(spec); spec.loader.exec_module(mdl8)
sys.path.insert(0, HERE); import fs_anim
fsbmp = importlib.util.spec_from_file_location("fsbmp", os.path.join(HERE, "fsbmp2png.py"))
fsb = importlib.util.module_from_spec(fsbmp); fsbmp.loader.exec_module(fsb)

UNIT = mdl8.UNIT
PROP_VARS = {0xEE, 0xF2, 0xF6, 0xFA}
GEAR_VARS = {0xB4, 0xBC, 0x156}
RAIN_VAR = 0x174
# FS9 gear parts (DICT GUIDs c_gear / l_gear / r_gear): frame 0 = up, 100 = down (100-200 = compression, unused)
GEAR_DREF = {0xB4: 0, 0xBC: 1, 0x156: 2}
# Gear is driven by il-18/gear/retract[i] = 1 - deploy_ratio (written by systems/hydraulics/gear_anim.lua):
# 0 = down, so Plane Maker and any view without the plugin show the gear down (as the L-39 Lotus gear does).
GEAR_RETRACT = "il-18/gear/retract[%d]"
GEAR_DRIVE = {k: (GEAR_RETRACT % i, 0.0, 100.0, 1.0, 0.0) for k, i in GEAR_DREF.items()}
# 0x182: nose-wheel steering about the strut (FS frames 100..200 = 0..360 deg); X-Plane positive steer = right
GEAR_DRIVE[0x182] = ("custom", ["ANIM_rotate 0 1 0 60 -60 -60 60 sim/flightmodel2/gear/tire_steer_actual_deg[0]"])
# FS9 XML part 0x102 "#200#(L:ladder_switch, bool) 100 *": frame 0 = stowed, 100 = down -> il-18/doors/ladder (0/1)
ANIM_DRIVE = dict(GEAR_DRIVE)
ANIM_DRIVE[0x102] = ("il-18/doors/ladder", 0.0, 100.0, 0.0, 1.0)
# FS9 DICT XML parts (frame formula in docs/FS9_INVENTORY.md) -> dataref, as (dataref, frame at v0, frame at v1, v0, v1)
ANIM_DRIVE.update({
    0xE4: ("il-18/doors/rear_door", 0.0, 100.0, 0.0, 1.0),                 # (L:reardoor_switch) 100 *
    0xFE: ("il-18/doors/cargo_hatch", 0.0, 100.0, 0.0, 1.0),               # (L:cargohatch_switch) 100 * (right side)
    # front entrance door (left side, FS z 7.26 m): frame 0 = closed, 99 = slid in and aft by 0.87 m. DICT code of
    # this entry is garbled (listed as a standard part); its neighbours are the door L: vars -> (L:cabbinedoor_switch).
    # Undriven it stayed at the rest pose (offset only) inside the fuselage: the door opening was always open.
    0xE8: ("il-18/doors/cabin_door", 0.0, 100.0, 0.0, 1.0),
    0xA4: ("il-18/engine/oil_radiator_1", 0.0, 100.0, 0.0, 1.0),           # radiator0 = engine 1 (x -9.3)
    0xA0: ("il-18/engine/oil_radiator_2", 0.0, 100.0, 0.0, 1.0),           # radiator1 = engine 2 (x -4.8)
    0xA8: ("il-18/engine/oil_radiator_3", 0.0, 100.0, 0.0, 1.0),           # radiator2 = engine 3 (x +4.2)
    0xAC: ("il-18/engine/oil_radiator_4", 0.0, 100.0, 0.0, 1.0),           # radiator3 = engine 4 (x +8.8)
    0xC0: ("il-18/lights/wing_light_extend", 0.0, 100.0, 0.0, 1.0),        # (L:lightwing) 100 *
    # Flaps: TRAILING EDGE FLAPS0 LEFT/RIGHT PERCENT, frame = percent. Each flap is a translation track
    # (aft + down along the slot) then a rotation track (0..~30 deg); the rotation table follows the
    # translation one under the same LOCAL_BASE (fixed in mdl8_extract.anim_table, 2026-11-23).
    0xC8: ("sim/flightmodel2/controls/flap1_deploy_ratio", 0.0, 100.0, 0.0, 1.0),   # left flap
    0xC4: ("sim/flightmodel2/controls/flap1_deploy_ratio", 0.0, 100.0, 0.0, 1.0),   # right flap
    0x160: ("il-18/cockpit/curtain_left", 0.0, 110.0, 0.0, 1.0),           # (L:shtorka) 110 *
    0xB8: ("sim/cockpit2/controls/gear_handle_down", 0.0, 100.0, 0.0, 1.0),  # GEAR HANDLE POSITION percent
    0xCC: ("sim/cockpit2/controls/flap_ratio", 50.0, 0.0, 0.0, 1.0),       # (2 - FLAPS HANDLE INDEX) * 25
    0xD4: ("sim/cockpit2/engine/actuators/throttle_ratio[0]", 50.0, 0.0, 0.0, 1.0),   # 50 - 50 * lever
    0xD8: ("sim/cockpit2/engine/actuators/throttle_ratio[1]", 50.0, 0.0, 0.0, 1.0),
    0xE0: ("sim/cockpit2/engine/actuators/throttle_ratio[2]", 50.0, 0.0, 0.0, 1.0),
    0xDC: ("sim/cockpit2/engine/actuators/throttle_ratio[3]", 50.0, 0.0, 0.0, 1.0),
    0xB0: ("sim/cockpit2/controls/elevator_trim", 100.0, 0.0, -1.0, 1.0),  # ELEVATOR TRIM PCT * -0.5 + 50
    0xD0: ("sim/cockpit2/controls/yoke_pitch_ratio", 0.0, 100.0, -1.0, 1.0),  # frame 100 = column aft (checked)
    0x164: ("sim/cockpit2/controls/yoke_roll_ratio", 0.0, 100.0, -1.0, 1.0),  # frame 100 = wheel right (checked)
    # --- cockpit switches of the FS9 VC (2026-11-24): the click zones already drive these datarefs; the levers
    #     now move with them. FS9 L:var bool * N -> frame N = on (tables end at N-1 or N).
    0x106: ("sim/cockpit2/switches/taxi_light_on", 0.0, 50.0, 0.0, 1.0),           # taxi lights
    0x10E: ("sim/cockpit2/switches/landing_lights_on", 0.0, 50.0, 0.0, 1.0),       # landing lights
    0x14E: ("sim/cockpit2/switches/navigation_lights_on", 0.0, 50.0, 0.0, 1.0),    # nav lights
    0x152: ("sim/cockpit2/switches/beacon_on", 0.0, 50.0, 0.0, 1.0),               # beacon
    0x116: ("sim/cockpit2/switches/avionics_power_on", 0.0, 10.0, 0.0, 1.0),       # radio power (bool 10 *)
    0x11A: ("il-18/lights/fuselage_light_extend", 0.0, 1.0, 0.0, 1.0),             # fuselage lights (bool): switch + nose flaps
    0x112: ("il-18/doors/cabin_door", 0.0, 100.0, 0.0, 1.0),                       # door handle
    0x146: ("il-18/cockpit/wiper_switch", 0.0, 50.0, 0.0, 1.0),                    # wiper knob
    0x132: ("sim/cockpit2/engine/actuators/fuel_pump_on[0]", 0.0, 50.0, 0.0, 1.0),  # fuel pumps 1-4
    0x12E: ("sim/cockpit2/engine/actuators/fuel_pump_on[1]", 0.0, 50.0, 0.0, 1.0),
    0x12A: ("sim/cockpit2/engine/actuators/fuel_pump_on[2]", 0.0, 50.0, 0.0, 1.0),
    0x126: ("sim/cockpit2/engine/actuators/fuel_pump_on[3]", 0.0, 50.0, 0.0, 1.0),
    0x136: ("sim/cockpit2/engine/actuators/mixture_ratio[0]", 0.0, 50.0, 0.0, 1.0),  # stop cocks 1-4
    0x13A: ("sim/cockpit2/engine/actuators/mixture_ratio[1]", 0.0, 50.0, 0.0, 1.0),
    0x13E: ("sim/cockpit2/engine/actuators/mixture_ratio[2]", 0.0, 50.0, 0.0, 1.0),
    0x142: ("sim/cockpit2/engine/actuators/mixture_ratio[3]", 0.0, 50.0, 0.0, 1.0),
    0x11E: ("sim/cockpit2/controls/aileron_trim", 0.0, 100.0, -1.0, 1.0),          # aileron trim knob
    0x122: ("sim/cockpit2/controls/rudder_trim", 0.0, 100.0, -1.0, 1.0),           # rudder trim knob
    0x14A: ("sim/cockpit2/controls/yoke_heading_ratio", 0.0, 100.0, -1.0, 1.0),    # rudder pedals
    0x16C: ("sim/cockpit2/controls/left_brake_ratio", 0.0, 100.0, 0.0, 1.0),       # BRAKE LEFT POSITION percent
    0x170: ("sim/cockpit2/controls/right_brake_ratio", 0.0, 100.0, 0.0, 1.0),      # BRAKE RIGHT POSITION percent
})
# FS9 POINT_VICALL variables (angles written by the sim) -> X-Plane surface deflections (acf wing indices):
# (dataref, v_lo, v_hi, angle_lo, angle_hi, sign rule tested on the part itself)
VICALL_DRIVE = {
    0x6E: ("sim/flightmodel2/wing/aileron1_deg[17]", -30, 30, -30, 30, "te_down"),    # left aileron
    0x70: ("sim/flightmodel2/wing/aileron1_deg[18]", -30, 30, -30, 30, "te_down"),    # right aileron
    0x76: ("sim/flightmodel2/wing/elevator1_deg[12]", -30, 30, -30, 30, "te_down"),   # elevators (one part)
    0x78: ("sim/flightmodel2/wing/rudder1_deg[19]", -30, 30, -30, 30, "te_right"),    # rudder
    0x15E: ("sim/cockpit2/controls/aileron_trim", -1, 1, -4, 4, "te_down"),           # aileron trim tab, RLE +-4
    0x18A: ("sim/cockpit2/controls/rudder_trim", -1, 1, -9, 9, "te_right"),           # rudder trim tab, RLE +-9
    0x17A: ("sim/flightmodel2/gear/tire_rotation_angle_deg[1]", 0, 360, 0, 360, "roll_fwd"),
    0x17E: ("sim/flightmodel2/gear/tire_rotation_angle_deg[2]", 0, 360, 0, 360, "roll_fwd"),
    0x186: ("sim/flightmodel2/gear/tire_rotation_angle_deg[0]", 0, 360, 0, 360, "roll_fwd"),
}
TEST_VALS = {GEAR_RETRACT % i: 0.0 for i in range(3)}
# VC textures that only duplicate exterior parts seen through the windows
VC_EXTERIOR_DUP = {"VC_DVIGATELI.BMP", "IL-38_KRILO_T.BMP", "IL-22 KRILO.BMP", "PROP_18S.BMP",
                   "FYZZ_1.BMP", "FYZ22_1.BMP", "FYZ22_3.BMP", "IL-188_T.BMP"}
GAU_LAYOUT = {"$_GAU1": (0, 1), "$_GAU2": (1, 1), "$_GAU3": (0, 0)}   # (col,row-from-bottom) in 2048 panel

# VC 3D click zones (FS mouse rects of the VC model). Key: FS help/event id or L: variable.
# Identification: event id + the DICT animation key the part uses (DICT order) + position in the cockpit.
EV = {
    0x31a1: ("throttle", 0), 0x31a2: ("throttle", 1), 0x31a3: ("throttle", 2), 0x31a4: ("throttle", 3),
    0x33d9: ("cmd_updown", "sim/flight_controls/flaps_up", "sim/flight_controls/flaps_down", "Кран закрылков"),
    0x3131: ("cmd", "sim/flight_controls/landing_gear_toggle", "Кран шасси"),
    0x3128: ("knob", "sim/flight_controls/pitch_trim_up", "sim/flight_controls/pitch_trim_down", "Триммер руля высоты"),
    0x3129: ("knob", "sim/flight_controls/aileron_trim_right", "sim/flight_controls/aileron_trim_left", "Триммер элеронов"),
    0x312a: ("knob", "sim/flight_controls/rudder_trim_right", "sim/flight_controls/rudder_trim_left", "Триммер руля направления"),
    0x3306: ("toggle", "sim/cockpit2/switches/taxi_light_on", "Фары рулёжные"),
    0x3302: ("toggle", "sim/cockpit2/switches/landing_lights_on", "Фары посадочные"),
    0x3301: ("toggle", "sim/cockpit2/switches/navigation_lights_on", "АНО"),
    0x3307: ("toggle", "sim/cockpit2/switches/beacon_on", "Маяк"),
    0x3311: ("toggle", "sim/cockpit2/switches/avionics_power_on", "Питание радиооборудования"),
    0x32e8: ("per_engine_toggle", "sim/cockpit2/engine/actuators/fuel_pump_on[%d]", "Топливный насос двигателя %d"),
    0x31f9: ("toggle", "sim/cockpit2/engine/actuators/mixture_ratio[0]", "Стоп-кран двигателя 1"),
    0x31fa: ("toggle", "sim/cockpit2/engine/actuators/mixture_ratio[1]", "Стоп-кран двигателя 2"),
    0x31fb: ("toggle", "sim/cockpit2/engine/actuators/mixture_ratio[2]", "Стоп-кран двигателя 3"),
    0x31fc: ("toggle", "sim/cockpit2/engine/actuators/mixture_ratio[3]", "Стоп-кран двигателя 4"),
}
LVAR = {  # FS L: variable -> il-18 dataref (created in core/glbl_drfs.lua) and tooltip
    "shtorka": ("il-18/cockpit/curtain_left", "Шторка левая"),
    "shtorkaprav": ("il-18/cockpit/curtain_right", "Шторка правая"),
    "Wiper": ("il-18/cockpit/wiper_switch", "Стеклоочиститель"),
    "lightwing": ("il-18/lights/wing_light_extend", "Выпуск фар в крыле"),
    "lightfuselage": ("il-18/lights/fuselage_light_extend", "Выпуск фар фюзеляжа"),
    "cabbinedoor": ("il-18/doors/cabin_door", "Дверь кабины экипажа"),
    "ladder": ("il-18/doors/ladder", "Трап"),
    "reardoor": ("il-18/doors/rear_door", "Задняя дверь"),
    "cargohatch": ("il-18/doors/cargo_hatch", "Багажный люк"),
    "radiator0_switch": ("il-18/engine/oil_radiator_1", "Створки маслорадиатора 1"),
    "radiator1_switch": ("il-18/engine/oil_radiator_2", "Створки маслорадиатора 2"),
    "radiator2_switch": ("il-18/engine/oil_radiator_3", "Створки маслорадиатора 3"),
    "radiator3_switch": ("il-18/engine/oil_radiator_4", "Створки маслорадиатора 4"),
}

def mouse_rects(m, o):
    """Decode one BGL mouse-rect list (0xBF at offset o) -> {index: [event_id, script]}."""
    d = m.d; out = {}; cur = None
    for i in range(m.u16(o + 2)):
        u = d[o + 4 + 44*i: o + 4 + 44*(i+1)]
        t = struct.unpack_from("<I", u, 0)[0]
        if t == 2:
            cur = [struct.unpack_from("<H", u, 4)[0], ""]; out[i] = cur
        elif t == 4 and cur is not None and struct.unpack_from("<I", u, 4)[0] == 2:
            cur[1] += u[8:].split(b"\0")[0].decode("latin1")
    return out

def manip_for(ev, script, part_x, engine_of_x):
    if ev in EV:
        e = EV[ev]; k = e[0]
        if k == "throttle":
            i = e[1]
            return ["ATTR_manip_drag_axis hand 0.000 0.030 -0.110 0 1 sim/cockpit2/engine/actuators/throttle_ratio[%d] РУД двигателя %d" % (i, i + 1)]
        if k == "cmd_updown": return ["ATTR_manip_command_switch_up_down up_down %s %s %s" % (e[1], e[2], e[3])]
        if k == "cmd": return ["ATTR_manip_command hand %s %s" % (e[1], e[2])]
        if k == "knob": return ["ATTR_manip_command_knob rotate_small %s %s %s" % (e[1], e[2], e[3])]
        if k == "toggle": return ["ATTR_manip_toggle hand 1 0 %s %s" % (e[1], e[2])]
        if k == "per_engine_toggle":
            i = engine_of_x(part_x)
            return ["ATTR_manip_toggle hand 1 0 %s %s" % (e[1] % i, e[2] % (i + 1))]
    mm = re.search(r"\(L:(\w+)", script or "")
    key = mm.group(1) if mm else None
    if key and key not in LVAR and key.endswith("_switch") and key[:-7] in LVAR: key = key[:-7]
    if key in LVAR:
        ref, tip = LVAR[key]
        return ["ATTR_manip_toggle hand 1 0 %s %s" % (ref, tip)]
    return None

GLASS_HDR = ["GLOBAL_specular 1.0", "BLEND_GLASS", "RAIN_scale 0.7"]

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

    objs = {}; manifest = dict(objects={}, skipped=[], props=[], gear=[], gear_anim=[], textures={}, gauges=[], todo_anim=[], clickables=[], clickables_unmapped=[])
    tex_needed = {}   # png name -> (source bmp, keep_alpha)

    def tex_of(dr):
        lst = m.texlists.get(dr["tl"], [])
        return lst[dr["tex"]] if dr["tex"] is not None and 0 <= dr["tex"] < len(lst) else "NONE"
    def translucent(dr):
        if dr["ml"] is None or dr["mat"] is None: return False
        a = mats_all[dr["ml"]][dr["mat"]][3]
        return 0.0 < a < 0.999
    def get_obj(key, texname, alpha, cockpit=False, glass_a=None, glass_rgb=None):
        if key in objs: return objs[key]
        if texname == "NONE" and glass_a is not None:
            png = "glass_tint_%02x%02x%02x_%02x.png" % (glass_rgb + (int(glass_a * 255),)); lit = None
            tex_needed[png] = ("TINT", (glass_rgb, glass_a))
        elif texname == "NONE":
            png = "fs_colors.png"; lit = None
        else:
            base = slug(texname) + ("_glass%02d" % int(glass_a * 100) if glass_a is not None else "")
            png = base + ".png"
            src = find_tex(texdir, texname)
            if src: tex_needed[png] = (src, glass_a if glass_a is not None else False)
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

    mr_cache = {}
    ev_x = defaultdict(list)
    for dr in m.draws:
        if dr["model"] == 1 and dr["mr"] >= 0 and dr.get("mrl"):
            if dr["mrl"] not in mr_cache: mr_cache[dr["mrl"]] = mouse_rects(m, dr["mrl"])
            ev = mr_cache[dr["mrl"]].get(dr["mr"], (0, ""))[0]
            pts = [mdl8.apply(dr["M"], *m.vertex(dr["vl"], dr["base"] + i)[:3]) for i in set(dr["idx"])]
            ev_x[ev].append(round(sum(p[0] for p in pts) / len(pts) * UNIT, 3))
    def engine_of_x(ev, px):
        xs = sorted(set(ev_x.get(ev, [px])))
        return lambda x: min(range(len(xs)), key=lambda i: abs(xs[i] - x))
    # one deflection sign per surface: decided on the part with the largest trailing-edge moment
    vsigns = {}
    for dr in m.draws:
        vv = [v for x in dr["anim"] if x[0] == "vicall" for k, v in fs_anim.vicall_vars(m, x[1])]
        if any(v in VICALL_DRIVE for v in vv):
            fs_anim.chain_lines(m, dr, ANIM_DRIVE, vdrive=VICALL_DRIVE, test_vals=TEST_VALS, signs=vsigns, probe=True)
    manifest["vicall_signs"] = {k: v[1] for k, v in vsigns.items()}
    for dr in m.draws:
        tex = tex_of(dr); conds = cond_list(dr); model = dr["model"]
        uvmap = pal_uv(dr) if tex == "NONE" else None
        prop_c = [c for c in conds if c[0] == "ifin" and c[1] in PROP_VARS]
        gear_c = [c for c in conds if c[0] == "iffloat" and c[1] in GEAR_VARS]
        vicalls = [a for a in dr["anim"] if a[0] == "vicall"]
        anims = [a for a in dr["anim"] if a[0] == "anim"]
        rec = dict(group=hex(dr["off"]), tex=tex, tris=len(dr["idx"]) // 3)
        if prop_c and vicalls:
            c = prop_c[-1]
            if c[4] or tex == "PROP_18S.BMP":       # 'else' variants and the FS blur disc: X-Plane draws its own disc
                manifest["skipped"].append(dict(rec, why="fs prop blur/else variant")); continue
            slow = (c[2] == 0 and c[3] == 0x1000)
            if slow and len(dr["idx"]) // 3 < 300:       # FS9 blades: replaced by the An-24 blades (tools/an24_props.py)
                manifest["skipped"].append(dict(rec, why="fs blade -> ext_props_an24.obj")); continue
            # pivot = translation of the VICALL in the draw's matrix chain = matrix origin
            vo, vz = vicalls[-1][2], vicalls[-1][3]          # hub origin and hub forward axis (FS z)
            piv = (vo[0]*UNIT, vo[1]*UNIT, -vo[2]*UNIT)
            ax = (vz[0], vz[1], -vz[2]); al = math.sqrt(sum(a*a for a in ax)) or 1
            dr["_axis"] = tuple(a/al for a in ax)
            dr["_piv"] = piv; dr["_slow"] = slow; dr["_var"] = c[1]; dr["_scope"] = "ext" if model == 0 else "vcx"
            manifest["props"].append(dict(rec, var=hex(c[1]), slow=slow, pivot=[round(p, 3) for p in piv], axis=[round(a, 4) for a in dr["_axis"]]))
            continue
        if model == 1 and tex.startswith("$_GAU"):
            col, row = GAU_LAYOUT[tex]
            o = get_obj("cockpit", "NONE", False, cockpit=True)
            uvm = lambda u, v, col=col, row=row: ((col + u) / 2.0, (row + v) / 2.0)
            o.add_group(tri_vertices(m, dr, uvm), header=["ATTR_cockpit"], footer=["ATTR_no_cockpit"])
            continue
        if any(c[0] == "iffloat" and c[1] == RAIN_VAR for c in conds):
            # FS9 rain-on-glass panes (shown by airspeed, DICT 0x174 RELATIVE WIND VELOCITY BODY Z): opaque untextured
            # quads over every window; X-Plane 12 draws its own rain on BLEND_GLASS + RAIN_scale -> drop them
            manifest["skipped"].append(dict(rec, why="fs rain-on-glass pane")); continue
        if tex.upper().startswith("RAINSECTOR"):
            # FS9 wiper-swept sector over the captain's windscreen (dark RAINSECTOR.BMP, shown with rain through a
            # material alpha): opaque black in X-Plane. X-Plane 12 wipers clear its own rain -> drop it.
            manifest["skipped"].append(dict(rec, why="fs wiper rain sector")); continue
        if model == 1 and tex == "PROP_18S.BMP":
            manifest["skipped"].append(dict(rec, why="fs prop blur disc (VC)")); continue
        alpha = translucent(dr)
        if model == 0:
            pref = "ext_gears" if gear_c else "ext_" + slug(tex)
        else:
            pref = ("vcx_" if tex.upper() in VC_EXTERIOR_DUP else "int_") + slug(tex)
        ga = grgb = None
        if alpha:
            mt = mats_all[dr["ml"]][dr["mat"]]; ga = round(mt[3], 2)
            grgb = tuple(int(max(0, min(1, c)) * 255) for c in mt[:3])
            pref = ("ext_glass" if model == 0 else "int_glass") + "_" + slug(tex) + "_%02d" % int(ga * 100)
            uvmap = (lambda u, v: (0.5, 0.5)) if tex == "NONE" else None
        key = pref
        o = get_obj(key, tex, alpha, glass_a=ga, glass_rgb=grgb) if not pref.startswith("ext_gears") else get_obj(key + "_" + slug(tex), tex, alpha)
        hdr = []; ftr = []
        if model == 1 and dr["mr"] >= 0 and dr.get("mrl"):
            if dr["mrl"] not in mr_cache: mr_cache[dr["mrl"]] = mouse_rects(m, dr["mrl"])
            ev, script = mr_cache[dr["mrl"]].get(dr["mr"], (0, ""))
            pts = [mdl8.apply(dr["M"], *m.vertex(dr["vl"], dr["base"] + i)[:3]) for i in set(dr["idx"])]
            px = sum(p[0] for p in pts) / len(pts) * UNIT
            mp = manip_for(ev, script, px, engine_of_x(ev, px))
            if mp:
                hdr, ftr = mp, ["ATTR_manip_none"]
                manifest["clickables"].append(dict(rec, event=hex(ev), script=script[:80], manip=mp[0]))
            else:
                manifest["clickables_unmapped"].append(dict(rec, event=hex(ev), script=script[:80]))
        if gear_c: manifest["gear"].append(dict(rec, var=hex(gear_c[-1][1])))
        vvars = [v for a in vicalls for k, v in fs_anim.vicall_vars(m, a[1])]
        if any(a[2] in ANIM_DRIVE for a in anims) or any(v in VICALL_DRIVE for v in vvars):
            # landing gear: keep the FS9 hierarchy (local vertices + translate/rotate chain on deploy_ratio)
            ghdr = ["ANIM_begin"]
            gk = [GEAR_DREF[x[2]] for x in anims if x[2] in GEAR_DREF]
            if gk:
                # strut + tyre compression: X-Plane lowers the airframe by the deflection, the FS gear has no
                # compression of its own -> lift the whole gear by the same amount so the tyres stay on the ground
                ghdr.append("ANIM_trans 0 0 0 0 1 0 0 1 sim/flightmodel2/gear/tire_vertical_deflection_mtr[%d]" % gk[0])
            for c in gear_c:     # FS draws these only while the gear is not fully up (c[1]: c_gear/l_gear/r_gear)
                if c[1] not in GEAR_DREF: continue
                ghdr.append("ANIM_hide 0.996 1 " + GEAR_RETRACT % GEAR_DREF[c[1]])
            ghdr += fs_anim.chain_lines(m, dr, ANIM_DRIVE, vdrive=VICALL_DRIVE, test_vals=TEST_VALS, signs=vsigns)
            manifest["gear_anim"].append(dict(rec, obj=o.name, keys=[hex(a[2]) for a in anims], vicall=[hex(v) for v in vvars]))
            o.add_group(fs_anim.local_tris(m, dr, uvmap), header=ghdr + hdr, footer=ftr + ["ANIM_end"])
            continue
        if anims: manifest["todo_anim"].append(dict(rec, obj=o.name, anim_keys=[a[2] for a in anims]))
        o.add_group(tri_vertices(m, dr, uvmap), header=hdr, footer=ftr)

    # --- props: one object per scope (ext = outside view, vcx = seen from the cockpit)
    for scope, tname in (("ext", "DVIGATELI.BMP"), ("vcx", "VC_DVIGATELI.BMP")):
        props = [dr for dr in m.draws if dr.get("_scope") == scope]
        if not props: continue
        hubs = sorted({round(dr["_piv"][0], 1) for dr in props})
        po = Obj8(scope + "_props", slug(tname) + ".png")
        src = find_tex(texdir, tname); tex_needed[po.tex] = (src, False)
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
        objs[scope + "_props"] = po
        manifest["prop_hubs_x_" + scope] = hubs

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
        if src == "TINT":
            rgb, a = keep_alpha
            Image.new("RGBA", (16, 16), rgb + (int(a * 255),)).save(os.path.join(objdir, png))
            manifest["textures"][png] = dict(source="material tint", alpha=a); continue
        im = fsb.convert(src)
        if keep_alpha is False:
            im = im.convert("RGB")
        else:   # glass: FS material alpha is the transparency, texture alpha was a reflection mask
            im = im.convert("RGB").convert("RGBA"); im.putalpha(int(keep_alpha * 255))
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
