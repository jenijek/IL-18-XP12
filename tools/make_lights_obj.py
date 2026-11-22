#!/usr/bin/env python3
"""Write objects/ext_lights.obj: X-Plane 12 parameterised lights at the FS9 [LIGHTS] positions (metres, x right, y up, z aft)."""
import sys
out = sys.argv[1]
L = []
def nav(side, x, y, z):
    if side == "left":
        L.append("LIGHT_PARAM airplane_nav_left_size %.4f %.4f %.4f 0.60 -0.50" % (x, y, z))
        L.append("LIGHT_PARAM airplane_nav_sp %.4f %.4f %.4f 0.90 0.10 0.00 0.00 20.00 -1.00 0.00 -0.50 0.50" % (x, y, z))
    elif side == "right":
        L.append("LIGHT_PARAM airplane_nav_right_size %.4f %.4f %.4f 0.60 0.50" % (x, y, z))
        L.append("LIGHT_PARAM airplane_nav_sp %.4f %.4f %.4f 0.02 0.74 0.36 0.00 20.00 1.00 0.00 -0.50 0.50" % (x, y, z))
    else:
        L.append("LIGHT_PARAM airplane_nav_tail_size %.4f %.4f %.4f 0.60 0.50" % (x, y, z))
        L.append("LIGHT_PARAM airplane_nav_sp %.4f %.4f %.4f 0.95 0.82 0.72 0.00 20.00 0.00 0.00 1.00 0.50" % (x, y, z))
def beacon(x, y, z, down):
    for ph in (0.25, 0.75):
        L.append("LIGHT_PARAM airplane_beacon_rotate %.4f %.4f %.4f 0.60 %.2f" % (x, y, z, ph))
        L.append("LIGHT_PARAM airplane_beacon_rotate_sp %.4f %.4f %.4f 0.60 %.2f 10.00 0.50" % (x, y, z, ph))
    L.append("LIGHT_PARAM full_custom_halo %.4f %.4f %.4f 1.00 0.00 0.00 1.00 2.00 0.00 %.2f 0.00 0.50" % (x, y, z, -1.0 if down else 1.0))
def landing(x, y, z, idx, kind="landing"):
    sp = "2.40 1.80 1.40 0.00 450.00 0.90" if kind == "landing" else "2.40 1.30 0.80 0.00 250.00 0.92"
    for part, s in (("core", 0.60 if kind == "landing" else 0.40), ("flare", 3.0 if kind == "landing" else 2.0), ("glow", 2.0 if kind == "landing" else 1.0)):
        L.append("LIGHT_PARAM airplane_%s_%s %.4f %.4f %.4f 0.00 -0.05 -1.00 %d %.2f" % (kind, part, x, y, z, idx, s))
    L.append("LIGHT_PARAM airplane_%s_sp %.4f %.4f %.4f %s" % (kind, x, y, z, sp.replace(" 0.00 ", " %d " % idx, 1)))
# FS9 Aircraft.cfg [LIGHTS] converted (ft -> m, z aft)
nav("left", -18.837, 0.549, -0.945); nav("right", 18.837, 0.549, -0.945); nav("tail", 0.0, 1.097, 19.355)
beacon(0.0, 8.001, 17.526, False); beacon(0.0, -0.792, 11.887, True)
landing(-1.052, -0.671, -13.868, 0); landing(1.036, -0.671, -13.868, 1)      # fuselage landing lights
landing(-18.593, 0.244, -0.762, 2); landing(18.593, 0.244, -0.762, 3)        # wing-tip landing lights
landing(-1.052, -0.671, -13.868, 0, "taxi"); landing(1.036, -0.671, -13.868, 0, "taxi")
open(out, "w", newline="\n").write("I\n800\nOBJ\n\nPOINT_COUNTS 0 0 0 0\n\n" + "\n".join(L) + "\n")
print(len(L), "lights")
