#!/usr/bin/env python3
"""Weight & balance check of il-18.acf, read from the acf itself (as X-Plane sees it).

MAC from the acf wing panels (wings 0-7 + ailerons 17/18, placed by their root quarter chord), empty mass and
CG, payload stations and fuel tanks from the acf; loadings of the RLE Il-18D (table 3, 100 seats 20 / 65 / 15).
CG limits RLE 1.5: 16-24 % MAC gear up, 18-26 % gear down.

usage: wb_check.py [il-18.acf]
"""
import math, sys

FT = 0.3048
P = {}
for l in open(sys.argv[1] if len(sys.argv) > 1 else "il-18.acf", encoding="latin1"):
    if l.startswith("P "):
        k, _, v = l[2:].rstrip("\n").partition(" "); P[k] = v
g = lambda k: float(P.get(k, 0))
LB = 0.45359237


def mac():
    """Mean aerodynamic chord of the right half wing (wings 1,3,5,7 + aileron 18), chord = main + aileron."""
    pan = {}
    for i in (1, 3, 5, 7, 18):
        p = "_wing/%d/" % i
        x0 = g(p + "_part_x") * FT; s = g(p + "_semilen_SEG") * FT * math.cos(math.radians(g(p + "_dihed_design")))
        cr, ct = g(p + "_Croot") * FT, g(p + "_Ctip") * FT
        qz = g(p + "_part_z") * FT; sw = math.tan(math.radians(g(p + "_sweep_design")))
        pan[i] = (x0, s, cr, ct, qz, sw)
    n = 2000; A = Sx = Sc2 = Sle = 0.0
    xmax = max(v[0] + v[1] for v in pan.values())
    for k in range(n):
        x = (k + 0.5) / n * xmax; dx = xmax / n
        c = 0.0; le = None
        for i, (x0, s, cr, ct, qz, sw) in pan.items():
            if x0 <= x <= x0 + s:
                t = (x - x0) / s; ci = cr + (ct - cr) * t
                lei = qz - 0.25 * cr + (x - x0) * sw + 0.25 * (cr - ci)
                c += ci
                if i != 18: le = lei
        if le is None: continue
        A += c * dx; Sc2 += c * c * dx; Sx += c * x * dx; Sle += c * le * dx
    m = Sc2 / A
    return m, Sle / A, Sx / A, 2 * A


MAC, LE, YMAC, S = mac()
pct = lambda z: (z - LE) / MAC * 100
empty = (g("acf/_m_empty") * LB, g("acf/_cgZ") * FT)
fwd, aft = pct(g("acf/_cgZ_fwd") * FT), pct(g("acf/_cgZ_aft") * FT)
fuel_max = g("acf/_m_fuel_max_tot") * LB
n_t = int(g("acf/_tank_rat/count") or 9)
tanks = []
for i in range(n_t):
    r = g("acf/_tank_rat/%d" % i)
    if r > 0:
        tanks.append((P.get("acf/_tank_name/%d" % i, str(i)), r,
                      tuple(g("acf/_tank_xyz/%d,%d" % (i, c)) * FT for c in range(3))))
fuel_z = sum(r * xyz[2] for _, r, xyz in tanks) / sum(r for _, r, _ in tanks)
st = []
for i in range(int(g("acf/_fixed_ref/i_count"))):
    st.append((P.get("acf/_fixed_name/%d" % i), g("acf/_fixed_ref/%d,2" % i) * FT, g("acf/_fixed_max/%d" % i) * LB))

print("Крыло acf: S %.1f м² (РЛЭ 140), САХ %.3f м (РЛЭ 4,052) на %.2f м от оси, носок САХ z %.3f м" % (S, MAC, YMAC, LE))
print("Пределы центровки в acf: %.1f … %.1f %% САХ (РЛЭ: 16–24 убрано / 18–26 выпущено)" % (fwd, aft))
print("Пустой снаряженный: %.0f кг (РЛЭ 33 760 + 907,5), ЦТ %.1f %% САХ" % (empty[0], pct(empty[1])))
print("Топливо max %.0f кг (РЛЭ 23 550), ЦТ топлива %.1f %% САХ" % (fuel_max, pct(fuel_z)))
for nm, r, (x, y, z) in tanks:
    print("  бак %-22s %6.0f кг  x %6.2f  y %5.2f  z %6.2f м  (%.1f %% САХ)" % (nm, r * fuel_max, x, y, z, pct(z)))
for nm, z, mx in st:
    print("  станция %-26s z %6.2f м  %6.1f %% САХ  max %5.0f кг" % (nm, z, pct(z), mx))

# RLE Il-18D summer layout: crew 5 x 80, cabin crew 4 x 80, 20 / 22 / 22 / 21 / 15 pax x 80, baggage 800 / 1200
load = [400, 320, 1600, 1760, 1760, 1680, 1200, 800, 1200]
def show(name, items, gear_down=True):
    m = sum(k for k, z in items); z = sum(k * z for k, z in items) / m
    lo, hi = (18, 26) if gear_down else (16, 24)
    c = pct(z); flag = "" if lo <= c <= hi else "  <-- вне пределов РЛЭ %d–%d %%" % (lo, hi)
    print("%-46s %7.0f кг  ЦТ %5.1f %% САХ%s" % (name, m, c, flag))
pay = [(k, s[1]) for k, s in zip(load, st)]
crew = pay[:2]
E = [empty]
print()
show("Пустой снаряженный", E)
show("Перегон: экипаж + полная заправка", E + crew + [(fuel_max, fuel_z)])
show("100 пасс., без топлива", E + pay)
fto = 64000 - sum(k for k, z in E + pay)
show("100 пасс., взлёт 64 т (топливо %.0f кг)" % fto, E + pay + [(fto, fuel_z)])
show("100 пасс., полёт, шасси убрано", E + pay + [(fto * 0.6, fuel_z)], gear_down=False)
show("100 пасс., посадка 52,6 т", E + pay + [(52600 - sum(k for k, z in E + pay), fuel_z)])
show("Без груза в X-Plane (всё в ЦТ пустого) + 18,6 т", E + [(fto, fuel_z)])
