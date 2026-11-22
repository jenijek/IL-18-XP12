# Ил-18 для X-Plane 12 (SASL3)

Перенос FS9-модели Ил-18 (визуальная модель, ВК и текстуры: Николай «bazis», Кирилл Коновалов,
Василий «NAYINK», Антон Кравченко; динамика: Алексей «aav912»; панель: Пётр Зеленкевич, Михаил «mikedet»)
в X-Plane 12 с кликабельной 3D-кабиной на SASL3. Архитектура плагина такая же, как в
An-24RV-CE (LincolnCFCruz).

> **Важно: перед публичным выпуском нужно разрешение авторов FS9-модели** на перенос их модели и текстур.

## Состояние: этап 1 (основа) готов

| Что | Состояние |
|---|---|
| Геометрия снаружи (58 760 треуг.) | извлечена из `IL-18.mdl`; 5 объектов `objects/ext_part*.obj` + стёкла `glass_part1.obj`, стоит в исходной позе |
| Винты | внутри `ext_part*.obj` (отдельные ANIM-группы): 3D-лопасти и коки 4 двигателей, вращаются от `prop_rotation_angle_deg[i]`; при `prop_is_disc` лопасти скрыты, диск рисует X-Plane |
| Виртуальная кабина (61 749 треуг.) | 6 объектов `objects/int_part*.obj` + `il-18_cockpit.obj` |
| Текстуры | атласы 2048×2048 DDS (DXT1/DXT5) с полной цепочкой мипмапов, карты PBR `*_nml.png` (NORMAL_METALNESS), ночные `*_lit.dds`; было 46 объектов и 54 текстуры, стало 12 объектов и 12 атласов |
| Места под приборы | 165 приборов FS пересчитаны в координаты панели SASL3 2048×2048: `docs/gauges_panel_map.csv` (проверено на рендере `docs/previews/vc_panel_mapping_check.png`) |
| Ливреи | по умолчанию — Аэрофлот RA-75498, ещё 4 в `liveries/` (в каждой лежат только отличающиеся текстуры) |
| SASL3-плагин | SASL3 3.23.3 установлен; каркас `plugins/il-18/` (core, components, panel_windows, по-системные папки), `components = {}` пуст |
| `.acf` | **ещё нет** — этап 2 (данные собраны в `docs/ACF_DATA_SHEET.md`) |
| Анимации FS (шасси, рули, двери, переключатели) | инвентаризированы (173 анимированные части, 27 частей шасси), не перенесены — этап 3 |

Пока `.acf` не собран, X-Plane самолёт не загрузит. Объекты можно проверять в Plane Maker
(Misc Objects) или в Blender (XPlane2Blender импортирует OBJ8).

## SASL3 runtime

В `plugins/il-18/` установлен **SASL3 Free Edition 3.23.3+76846fc** (с https://1-sim.aero). Конфигурация проекта SASL: `data/modules/configuration/configuration.ini` (id=1818, name=Il-18).
SASL можно использовать в бесплатных проектах. Распространять его отдельно от самолёта лицензия запрещает (`plugins/il-18/License`).

Обновление до следующих версий:

```
python tools/install_sasl.py SASL-vX.Y.Z.zip
```

Скрипт заменяет `64/`, `liblinux/`, `data/api/`, `data/init/`, `data/components/`, `License`, `version.txt`.
Наш код в `data/modules/` он не трогает. Старую версию скрипт сначала переносит в `plugins/il-18/_sasl_backup_<дата>/`,
для отката её достаточно вернуть на место.

Проверка кода без X-Plane (синтаксис и загрузка `main.lua` с макетом SASL, нужен `texlua` или `lua`):

```
cd plugins/il-18/data/modules && texlua ../../../../tools/sasl_smoke.lua "$PWD"
```

## Структура

```
il-18_cockpit.obj        кабина: только лица приборов, ATTR_cockpit -> панель SASL3
objects/                 ext_part* (снаружи), int_part* (кабина), glass_part* (стёкла); атласы *_atlasN.dds/_nml.png/_lit.dds
liveries/<имя>/objects/  текстуры, которыми ливрея отличается от исходной
plugins/il-18/data/modules/   код SASL3 (см. CLAUDE.md)
tools/                   конвейер FS9 -> X-Plane (повторяемый)
docs/                    ROADMAP, паспорт данных для acf, инвентаризация FS9, карта приборов, превью
```

Повторная сборка объектов из исходников FS9 описана в `tools/README.md`.
