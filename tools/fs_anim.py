#!/usr/bin/env python3
"""FS9 MDL8 animation chains -> X-Plane OBJ8 ANIM blocks.

A draw in the MDL8 sits under a chain of transforms (outer -> inner), recorded by mdl8_extract in dr["anim"]:
  ("mat", o)          0xAF static matrix: rotation + translation
  ("anim", o, key)    0xAD BGL_ANIMATE_INDIRECT: keyframed rotation (quaternion) or translation, then offset t
  ("vicall", o, ...)  0x46 POINT_VICALL: translation (x, y, z)
The raw vertex is in the innermost frame; world = v * L_inner * ... * L_outer (row vectors, FS units, FS axes).

In OBJ8 the transforms of one ANIM_begin block are listed outermost first (vertex gets the last one first), so each
element becomes "translate, then rotate" lines. FS axes (x right, y up, z fwd, left-handed) -> X-Plane (x, y, -z):
a column rotation C becomes S C S with S = diag(1, 1, -1); rotations are right-handed (OBJ8: counter-clockwise looking
down the axis arrow).
"""
import math, struct
import mdl8_extract as mdl8

UNIT = mdl8.UNIT
S = (1.0, 1.0, -1.0)


def _col_xp(Lrow):
    """FS row-vector 4x4 -> X-Plane column 3x3."""
    C = [[Lrow[j][i] for j in range(3)] for i in range(3)]          # transpose: column convention
    return [[C[i][j] * S[i] * S[j] for j in range(3)] for i in range(3)]


def _axis_angle(C):
    tr = C[0][0] + C[1][1] + C[2][2]
    ang = math.acos(max(-1.0, min(1.0, (tr - 1) / 2)))
    if ang < 1e-6: return None, 0.0
    ax = (C[2][1] - C[1][2], C[0][2] - C[2][0], C[1][0] - C[0][1])
    n = math.sqrt(sum(a * a for a in ax))
    if n < 1e-9:                                                   # 180 deg: axis from the symmetric part
        i = max(range(3), key=lambda k: C[k][k])
        ax = [math.sqrt(max(0.0, (C[k][k] + 1) / 2)) if k == i else 0.0 for k in range(3)]
        for k in range(3):
            if k != i: ax[k] = C[i][k] / (2 * ax[i])
        n = math.sqrt(sum(a * a for a in ax))
    return tuple(a / n for a in ax), math.degrees(ang)


def _euler_xyz(C):
    """C = Rx(a) Ry(b) Rz(c), degrees."""
    b = math.asin(max(-1.0, min(1.0, C[0][2])))
    if abs(math.cos(b)) > 1e-6:
        a = math.atan2(-C[1][2], C[2][2]); c = math.atan2(-C[0][1], C[0][0])
    else:
        a = math.atan2(C[2][1], C[1][1]); c = 0.0
    return [math.degrees(v) for v in (a, b, c)]


def _unwrap(seq):
    out = [seq[0]]
    for v in seq[1:]:
        while v - out[-1] > 180: v -= 360
        while v - out[-1] < -180: v += 360
        out.append(v)
    return out


def _simplify(keys, tol):
    """Drop interior keys that linear interpolation of their neighbours reproduces within tol (per value)."""
    if len(keys) <= 2: return keys
    out = [keys[0]]
    for i in range(1, len(keys) - 1):
        a, b, c = out[-1], keys[i], keys[i + 1]
        u = (b[0] - a[0]) / ((c[0] - a[0]) or 1)
        if any(abs(a[k] + (c[k] - a[k]) * u - b[k]) > tol for k in range(1, len(b))): out.append(b)
    return out + [keys[-1]]


def _trans_line(t):
    x, y, z = (t[i] * S[i] * UNIT for i in range(3))
    if abs(x) + abs(y) + abs(z) < 1e-7: return []
    return ["ANIM_trans %.5f %.5f %.5f %.5f %.5f %.5f 0 0 no_ref" % (x, y, z, x, y, z)]


def _static_rot(C):
    ax, ang = _axis_angle(C)
    if ax is None: return []
    return ["ANIM_rotate %.6f %.6f %.6f %.4f %.4f 0 0 no_ref" % (ax + (ang, ang))]


def _keyed_rot(samples, dref):
    """samples: [(dataref value, C)]. One axis if the motion is about a fixed axis, else Euler X, Y, Z."""
    aa = [_axis_angle(C) for v, C in samples]
    axes = [ax for ax, ang in aa if ax is not None and ang > 0.05]
    if not axes: return _static_rot(samples[0][1])
    ref = axes[0]
    if all(abs(sum(a[i] * ref[i] for i in range(3))) > 0.9995 for a in axes):
        angs = []
        for ax, ang in aa:
            if ax is None: angs.append(0.0); continue
            angs.append(ang if sum(ax[i] * ref[i] for i in range(3)) > 0 else -ang)
        angs = _unwrap(angs)
        out = ["ANIM_rotate_begin %.6f %.6f %.6f %s" % (ref + (dref,))]
        keys = _simplify([(v, a) for (v, C), a in zip(samples, angs)], 0.02)
        out += ["ANIM_rotate_key %.4f %.4f" % k for k in keys]
        return out + ["ANIM_rotate_end"]
    eul = [_euler_xyz(C) for v, C in samples]
    out = []
    for k, axis in enumerate(("1 0 0", "0 1 0", "0 0 1")):
        angs = _unwrap([e[k] for e in eul])
        if max(abs(a) for a in angs) < 0.05: continue
        out.append("ANIM_rotate_begin %s %s" % (axis, dref))
        keys = _simplify([(v, a) for (v, C), a in zip(samples, angs)], 0.02)
        out += ["ANIM_rotate_key %.4f %.4f" % k for k in keys]
        out.append("ANIM_rotate_end")
    return out


def _keyed_trans(samples, dref):
    out = ["ANIM_trans_begin %s" % dref]
    keys = _simplify([(v,) + tuple(t[i] * S[i] * UNIT for i in range(3)) for v, t in samples], 0.0005)
    for k in keys:
        out.append("ANIM_trans_key %.4f %.5f %.5f %.5f" % k)
    return out + ["ANIM_trans_end"]


def chain_lines(m, dr, drive, fixed_frame=100.0):
    """OBJ8 transform lines (outer -> inner) for dr's chain.

    drive: {anim key: (dataref, frame_lo, frame_hi, value_lo, value_hi)} -- keys driven by a dataref, linear map
           frame = frame_lo + (value - value_lo) * (frame_hi - frame_lo) / (value_hi - value_lo);
           or {key: ("custom", [lines])} to replace the FS rotation by hand-written lines (offset t is kept).
    Keys not in drive are frozen at fixed_frame.
    """
    d = m.d; out = []
    for a in dr["anim"]:
        if a[0] == "mat":
            o = a[1]
            t = struct.unpack_from("<3f", d, o + 2); r = struct.unpack_from("<9f", d, o + 14)
            L = [[r[0], r[1], r[2], 0], [r[3], r[4], r[5], 0], [r[6], r[7], r[8], 0], [0, 0, 0, 1]]
            out += _trans_line(t) + _static_rot(_col_xp(L))
        elif a[0] == "vicall":
            o = a[1]
            out += _trans_line((m.s16(o + 4), m.s16(o + 6), m.s16(o + 8)))
        elif a[0] == "anim":
            o, key = a[1], a[2]
            t = struct.unpack_from("<3f", d, o + 18)
            out += _trans_line(t)
            tab = m.anim_table(o)
            if tab is None: continue
            typ, ks = tab
            spec = drive.get(key)
            if spec and spec[0] == "custom":
                out += spec[1]; continue
            if spec:
                dref, f0, f1, v0, v1 = spec
                frames = sorted({f0, f1} | {k[0] for k in ks if f0 < k[0] < f1})
                val = lambda f: v0 + (f - f0) * (v1 - v0) / (f1 - f0)
                if typ == 1:
                    out += _keyed_trans([(val(f), m.anim_eval(tab, f)[3][:3]) for f in frames], dref)
                else:
                    out += _keyed_rot([(val(f), _col_xp(m.anim_eval(tab, f))) for f in frames], dref)
            else:
                Lf = m.anim_eval(tab, fixed_frame)
                if typ == 1: out += _trans_line(Lf[3][:3])
                else: out += _static_rot(_col_xp(Lf))
    return out


def local_tris(m, dr, uvmap=None):
    """Triangles in the innermost frame (X-Plane axes, metres), CW wrt normal like build_xp_objects.tri_vertices."""
    out = []; t = dr["idx"]; cache = {}
    def V(li):
        if li not in cache:
            x, y, z, nx, ny, nz, u, v = m.vertex(dr["vl"], dr["base"] + li)
            U, VV = u, 1.0 - v
            if uvmap: U, VV = uvmap(U, VV)
            cache[li] = (x * UNIT, y * UNIT, -z * UNIT, nx, ny, -nz, U, VV)
        return cache[li]
    for j in range(0, len(t) - 2, 3):
        a, b, c = V(t[j]), V(t[j + 1]), V(t[j + 2])
        e1 = [b[i] - a[i] for i in range(3)]; e2 = [c[i] - a[i] for i in range(3)]
        n = (e1[1] * e2[2] - e1[2] * e2[1], e1[2] * e2[0] - e1[0] * e2[2], e1[0] * e2[1] - e1[1] * e2[0])
        dn = sum(n[i] * (a[3 + i] + b[3 + i] + c[3 + i]) for i in range(3))
        out.append((a, c, b) if dn > 0 else (a, b, c))
    return out


# ------------------------------------------------------------------ OBJ8 evaluator (for self-checks)
def _rot(ax, deg):
    x, y, z = ax; c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg)); C = 1 - c
    return [[c + x * x * C, x * y * C - z * s, x * z * C + y * s],
            [y * x * C + z * s, c + y * y * C, y * z * C - x * s],
            [z * x * C - y * s, z * y * C + x * s, c + z * z * C]]


def _interp(keys, v):
    if v <= keys[0][0]: return keys[0][1:]
    if v >= keys[-1][0]: return keys[-1][1:]
    for (a, *pa), (b, *pb) in zip(keys, keys[1:]):
        if a <= v <= b:
            u = (v - a) / ((b - a) or 1)
            return [pa[i] + (pb[i] - pa[i]) * u for i in range(len(pa))]


def eval_lines(lines, values, p):
    """Apply OBJ8 transform lines to point p (X-Plane frame); values: {dataref: value}."""
    ops = []; i = 0
    while i < len(lines):
        w = lines[i].split()
        if w[0] == "ANIM_trans":
            ops.append(("t", [float(x) for x in w[1:4]]))
        elif w[0] == "ANIM_rotate":
            ops.append(("r", [float(x) for x in w[1:4]], float(w[4])))
        elif w[0] in ("ANIM_rotate_begin", "ANIM_trans_begin"):
            rot = w[0] == "ANIM_rotate_begin"
            ax = [float(x) for x in w[1:4]] if rot else None; dref = w[-1]; keys = []; i += 1
            while not lines[i].startswith("ANIM_rotate_end") and not lines[i].startswith("ANIM_trans_end"):
                keys.append([float(x) for x in lines[i].split()[1:]]); i += 1
            val = _interp(keys, values.get(dref, 0.0))
            ops.append(("r", ax, val[0]) if rot else ("t", val))
        i += 1
    for op in reversed(ops):
        if op[0] == "t": p = [p[k] + op[1][k] for k in range(3)]
        else:
            R = _rot(op[1], op[2]); p = [sum(R[r][k] * p[k] for k in range(3)) for r in range(3)]
    return p
