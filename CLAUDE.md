# Il-18 X-Plane 12 — development guide

Il-18 for X-Plane 12, converted from the FS9 model; systems in a SASL3 (Lua) plugin under
`plugins/il-18/data/`. The architecture is copied deliberately from **An-24RV-CE**
(LincolnCFCruz); its `CLAUDE.md` is the reference for anything not covered here.

## Hard Rules (same numbering as An-24RV-CE — do not renumber)

1. **Datarefs are a frozen public contract.** OBJ animations, manipulators, SmartCopilot and
   cross-module reads bind to exact `il-18/...` names. Never rename one.
2. **Behaviour-preserving changes only** unless explicitly asked. Changing a computed value is a behaviour change.
3. **Sources are UTF-8 without BOM, LF line endings** (`.editorconfig` is the authority).
4. **Core helpers must not bind `il-18/...` datarefs at include time.** `glbl_draw` is included before `glbl_drfs`; resolve lazily.
5. **Component order = draw / z-order = update order.**
6. **Russian instrument names are domain-authentic** (`ikm_3d`, `ark11_logic`, `vd10_3d` …) — keep them.
7. **One owner per computed dataref** — exactly one `*_logic` writes it; 3D/2D modules render and set raw inputs only.

Project-specific additions:

8. **Every change has a backup and a rollback.** Before editing the acf, an OBJ or any module, keep the previous version.
9. **`objects/*.obj` and `il-18_cockpit.obj` are generated** by `tools/build_xp_objects.py` until Stage 3 ends.
   Fix the pipeline, not the output. Manual (Blender) work starts after Stage 3.
10. **Calibration source is the РЛЭ Ил-18**, not the FS9 numbers. FS9 values in `docs/ACF_DATA_SHEET.md` are starting points.
11. **SASLLog.txt must stay clean** (no WARN/ERROR) with a working aircraft; temporary debug prints are removed before delivery.

## Layout

- `plugins/il-18/data/modules/main.lua` — entry point; `components = {…}` is the per-frame update order.
- `core/` — shared helpers on `_G` (`glbl_func`, `glbl_draw`, `glbl_cursors`, `glbl_sounds`, `glbl_drfs`, `glbl_controls`, `panel_logic`), ported from An-24 with the namespace changed to `il-18/`.
- `components/` — project-owned widgets (texture, needle, tape, digitstape, switch, lamp, rotary, lever, clickable …).
- `panels/panel_windows.lua` — all popups in one declarative table; commands `Il-18/Panels/panel_N`.
- `systems/<system>/` — `*_logic` / `*_3d` / `*_2d` / `*_anim` together, one folder per system.
- `data/api`, `data/init`, `data/components`, `64/`, `liblinux/` — vendored SASL3 runtime, **not edited**, copied from the An-24 install.

## Coordinates and panel

- Aircraft reference point = FS model origin. OBJ units metres, x right, y up, z aft.
- Panel texture 4096×4096 (`PANEL_SCALE = 2` in `main.lua`; positions are written in 2048-layout units and wrapped in `pp{…}`): FS `$_gau1` → top-left quadrant, `$_gau2` → top-right, `$_gau3` → bottom-left,
  bottom-right is free. SASL positions are `pp{x, y_from_bottom, w, h}` in 2048 units; every FS gauge is listed in
  `docs/gauges_panel_map.csv`.

## Module types

`*_logic` computes (no `components`), `*_3d` renders a 3D-panel area (`position = {x,y,w,h}`),
`*_2d` renders a popup, `*_anim` drives animation datarefs only.
