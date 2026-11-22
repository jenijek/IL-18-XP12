#!/usr/bin/env python3
"""Weight & balance check for il-18.acf: RLE Il-18D layout (table 3) on payload stations, CG in % MAC (RLE 1.5)."""
MAC, LE = 4.055, -1.835                      # make_acf report: MAC length, MAC leading edge z (m, aft +)
pct = lambda z: (z - LE) / MAC * 100
EMPTY = (34667.5, LE + 0.11 * MAC)           # RLE 33 760 + 907.5 kg, CG 11 % MAC
FUEL_Z, FUEL_MAX = -0.622, 23550.0           # tanks centroid (make_acf), RLE 6.6
# station: name, z (m), kg at the standard summer layout (100 seats: 20 / 65 / 15), max kg
ST = [("Экипаж кабины (5)",            -13.0,  400,  400),
      ("Бортпроводники (4)",            -5.0,  320,  320),
      ("Передний салон (20 PAX)",       -9.8, 1600, 1600),
      ("Основной салон, перед (32 PAX)", -0.3, 2560, 2560),
      ("Основной салон, зад (33 PAX)",   5.1, 2640, 2640),
      ("Задний салон (15 PAX)",          9.7, 1200, 1200),
      ("Передний багажник",             -7.5,  800, 2000),
      ("Задний багажник",                6.5, 1200, 2000)]
def cg(items):
    m = sum(k for k, z in items); return m, sum(k * z for k, z in items) / m
def show(name, items):
    m, z = cg(items); print("%-44s %7.0f kg  CG %5.1f %% MAC" % (name, m, pct(z)))
crew = [(k, z) for n, z, k, mx in ST[:2]]
full = [(k, z) for n, z, k, mx in ST]
fuel_to = 64000 - sum(k for k, z in [EMPTY] + full)
for p in ST: print("  %-34s z %6.2f m  %5.1f %% MAC  %5d kg (max %d)" % (p[0], p[1], pct(p[1]), p[2], p[3]))
show("Пустой снаряженный", [EMPTY])
show("Перегон: экипаж + полная заправка", [EMPTY] + crew + [(FUEL_MAX, FUEL_Z)])
show("100 PAX, без топлива", [EMPTY] + full)
show("100 PAX, взлёт 64 т (топливо %.0f кг)" % fuel_to, [EMPTY] + full + [(fuel_to, FUEL_Z)])
show("100 PAX, посадка, остаток 5 т", [EMPTY] + full + [(5000, FUEL_Z)])
show("Только передний салон + полная заправка", [EMPTY] + crew + [(1600, -9.8), (FUEL_MAX, FUEL_Z)])
show("Только задние места + 5 т топлива", [EMPTY] + crew + [(2640, 5.1), (1200, 9.7), (1200, 6.5), (5000, FUEL_Z)])
